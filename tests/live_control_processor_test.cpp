#include "BoundedReflection.hpp"
#include "ExplicitWake.hpp"
#include "LiveControlProcessor.hpp"
#include "LocalGooseDialogue.hpp"
#include "LocalGooseDialogueV2.hpp"
#include "LocalGooseDialogueV3.hpp"
#include "OpenAIActivation.hpp"
#include "../src/Sha256.hpp"

#include <gaudere/persistence/sqlite/BudgetStore.hpp>
#include <gaudere/persistence/sqlite/TaskStore.hpp>
#include <gaudere/persistence/sqlite/WakeIntentStore.hpp>
#include <gaudere/scheduling/wake/WakeIntentRuntime.hpp>
#include <gaudere/work/Runtime.hpp>

#include <chrono>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>

namespace {

using namespace gaudere_agent;

int failures = 0;

void expect(const bool condition, const std::string& message)
{
    if (!condition) {
        std::cerr << "FAIL: " << message << '\n';
        ++failures;
    }
}

struct TemporaryDatabase {
    TemporaryDatabase()
    {
        path = std::filesystem::temp_directory_path()
            / ("gaudere-live-control-processor-test-" + std::to_string(
                std::chrono::steady_clock::now().time_since_epoch().count()) + ".db");
    }
    ~TemporaryDatabase()
    {
        std::error_code ignored;
        std::filesystem::remove(path, ignored);
        std::filesystem::remove(path.string() + "-wal", ignored);
        std::filesystem::remove(path.string() + "-shm", ignored);
    }
    std::filesystem::path path;
};

struct Harness {
    Harness(const std::filesystem::path& path,
            const bool openai_enabled,
            const bool wake_enabled = false,
            std::string local_goose_dialogue_model_sha256 = {},
            const std::filesystem::path* dialogue_thread_path = nullptr,
            const std::filesystem::path* dialogue_completion_path = nullptr)
        : store(path.string()),
          budget_store(path.string()),
          wake_store(path.string()),
          runtime(store, [] { return std::chrono::system_clock::now(); }),
          wake_runtime(wake_store, [] { return std::chrono::system_clock::now(); },
                       explicit_wake_scope, {explicit_wake_max_total}),
          explicit_wake(store, wake_runtime),
          dialogue_thread_store(
              dialogue_thread_path
                  ? std::make_unique<LocalGooseDialogueThreadStore>(
                        dialogue_thread_path->string())
                  : nullptr),
          dialogue_completion_store(
              dialogue_completion_path
                  ? std::make_unique<LocalGooseDialogueCompletionFeedStore>(
                        dialogue_completion_path->string())
                  : nullptr),
          processor(runtime, store, budget_store,
                    OpenAIActivation::bootstrap_budget_policy(), openai_enabled,
                    wake_enabled ? &explicit_wake : nullptr, {}, {},
                    std::move(local_goose_dialogue_model_sha256),
                    dialogue_thread_store.get(),
                    dialogue_completion_store.get())
    {
        runtime.recover();
    }

    gaudere::persistence::sqlite::TaskStore store;
    gaudere::persistence::sqlite::BudgetStore budget_store;
    gaudere::persistence::sqlite::WakeIntentStore wake_store;
    gaudere::work::Runtime runtime;
    gaudere::scheduling::wake::WakeIntentRuntime wake_runtime;
    ExplicitWake explicit_wake;
    std::unique_ptr<LocalGooseDialogueThreadStore> dialogue_thread_store;
    std::unique_ptr<LocalGooseDialogueCompletionFeedStore>
        dialogue_completion_store;
    LiveControlProcessor processor;
    LiveControlMailbox mailbox;
};

gaudere::work::Task reflection_source(std::string id, std::string decision)
{
    gaudere::work::Task task;
    task.id = std::move(id);
    task.idempotency_key = "cognition.reflect.v1:" + task.id;
    task.kind = bounded_reflection_task_kind;
    task.input_content_type = "text/plain; charset=utf-8";
    task.input = "live control source fixture";
    task.limits.max_input_bytes = 4096;
    task.limits.max_output_bytes = 4096;
    task.limits.max_runtime = std::chrono::seconds{1};
    task.limits.max_attempts = 2;
    task.attempts_started = 1;
    task.status = gaudere::work::TaskStatus::succeeded;
    task.result = gaudere::work::TaskResult{
        bounded_reflection_decision_content_type, std::move(decision), {}, {}};
    return task;
}

void test_echo_submission_is_durable()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_echo,
                           "echo-live", "bonjour"});

    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();
    const auto task = harness.store.find("echo-live");

    expect(processed.processed == 1 && processed.work_may_be_pending,
           "echo submission asks the worker loop to dispatch pending work");
    expect(reply.ok && reply.code == 0,
           "echo submission receives successful durable acknowledgement");
    expect(reply.body.find("status=pending") != std::string::npos,
           "echo reply is a durable pending Task report");
    expect(task && task->kind == "local.echo" && task->input == "bonjour",
           "echo command is persisted through Runtime on worker side");
    expect(task && task->limits.max_attempts == 1,
           "live echo uses the same bounded local task policy");
}

void test_openai_submission_requires_activated_provider()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_openai,
                           "ai-disabled", "bonjour"});

    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();

    expect(processed.processed == 1 && !processed.work_may_be_pending,
           "disabled provider does not create dispatchable work");
    expect(!reply.ok && reply.code == 4
               && reply.body.find("not enabled") != std::string::npos,
           "OpenAI submission is explicitly rejected when service is offline-provider mode");
    expect(!harness.store.find("ai-disabled"),
           "disabled provider command creates no durable Task");
}

void test_openai_submission_uses_bounded_task_factory()
{
    TemporaryDatabase database;
    Harness harness(database.path, true);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_openai,
                           "ai-live", "réponds brièvement"});

    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();
    const auto task = harness.store.find("ai-live");

    expect(processed.work_may_be_pending && reply.ok,
           "enabled OpenAI command creates pending work");
    expect(task && task->kind == "provider.openai.responses",
           "live OpenAI command uses provider task kind");
    expect(task && task->limits.max_input_bytes == 16 * 1024
               && task->limits.max_output_bytes == 64 * 1024
               && task->limits.max_attempts == 2,
           "live OpenAI command reuses bounded OpenAI Task factory");
}

void test_reflection_submission_requires_activated_provider()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_reflection,
                           "reflect-disabled", "Consider one next step."});

    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();

    expect(processed.processed == 1 && !processed.work_may_be_pending,
           "disabled provider does not create reflection work");
    expect(!reply.ok && reply.code == 4
               && reply.body.find("not enabled") != std::string::npos,
           "reflection is rejected when provider capability is disabled");
    expect(!harness.store.find("reflect-disabled"),
           "disabled reflection creates no durable Task");
}

void test_reflection_submission_is_bounded_and_explicit()
{
    TemporaryDatabase database;
    Harness harness(database.path, true);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_reflection,
                           "reflect-live", "Consider one next step."});

    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();
    const auto task = harness.store.find("reflect-live");

    expect(processed.work_may_be_pending && reply.ok,
           "explicit reflection command creates pending work");
    expect(task && task->kind == bounded_reflection_task_kind
               && task->idempotency_key
                    == "cognition.reflect.v1:reflect-live",
           "reflection command uses distinct deterministic task identity");
    expect(task && task->input.find("Consider one next step.")
                       != std::string::npos
               && task->input.find("proposal only") != std::string::npos,
           "reflection persists fixed prompt and bounded objective");
    expect(task && task->limits.max_input_bytes == 16 * 1024
               && task->limits.max_output_bytes == 4096
               && task->limits.max_attempts == 2,
           "reflection live control applies hard task limits");
}

void test_local_goose_dialogue_requires_explicit_capability()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue,
            "dialogue-disabled", "Bonjour Gaudere."});

    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();

    expect(processed.processed == 1 && !processed.work_may_be_pending,
           "disabled local dialogue creates no dispatchable work");
    expect(!reply.ok && reply.code == 4
               && reply.body.find("not enabled") != std::string::npos,
           "local dialogue is rejected until a fixed model hash is configured");
}

void test_local_goose_dialogue_submission_is_durable_and_idempotent()
{
    TemporaryDatabase database;
    const std::string model_sha(64, 'a');
    Harness harness(database.path, false, false, model_sha);

    const auto expected = make_local_goose_dialogue_task(
        "dialogue-live-001", "Bonjour Gaudere.", model_sha);

    auto first = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue,
            "dialogue-live-001", "Bonjour Gaudere."});
    const auto first_processed = harness.processor.process(harness.mailbox);
    const auto first_reply = first->wait();
    const auto stored = harness.store.find(expected.id);

    expect(first_processed.work_may_be_pending && first_reply.ok,
           "local dialogue submission creates pending provider-free work");
    expect(stored && stored->kind == local_goose_dialogue_task_kind,
           "local dialogue command persists canonical dialogue Task");
    expect(stored && stored->idempotency_key == expected.idempotency_key,
           "local dialogue request identity is durable and single-use");
    expect(first_reply.body.find(expected.id) != std::string::npos,
           "local dialogue acknowledgement returns durable Task identity");

    auto retry = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue,
            "dialogue-live-001", "Bonjour Gaudere."});
    const auto retry_processed = harness.processor.process(harness.mailbox);
    const auto retry_reply = retry->wait();

    expect(retry_processed.work_may_be_pending && retry_reply.ok,
           "exact local dialogue retry is idempotently acknowledged");
    expect(retry_reply.body.find(expected.id) != std::string::npos,
           "exact retry refers to the original durable dialogue Task");

    const auto conflicting = make_local_goose_dialogue_task(
        "dialogue-live-001", "Message différent.", model_sha);
    auto conflict = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue,
            "dialogue-live-001", "Message différent."});
    const auto conflict_processed = harness.processor.process(harness.mailbox);
    const auto conflict_reply = conflict->wait();

    expect(!conflict_processed.work_may_be_pending
               && !conflict_reply.ok && conflict_reply.code == 4
               && conflict_reply.body.find("conflict") != std::string::npos,
           "reusing a dialogue request id with different bytes fails closed");
    expect(!harness.store.find(conflicting.id),
           "conflicting dialogue retry creates no second Task");
}

gaudere::work::Task succeeded_v2_root(
    const std::string& request_id,
    const std::string& message,
    const std::string& model_sha,
    const std::string& response)
{
    auto task = make_local_goose_dialogue_v2_root_task(
        request_id, message, model_sha);
    const auto inspection = inspect_local_goose_dialogue_v2_task(task);
    task.status = gaudere::work::TaskStatus::succeeded;
    task.attempts_started = 1;
    task.result = gaudere::work::TaskResult{
        local_goose_dialogue_v2_response_content_type,
        make_local_goose_dialogue_v2_response(inspection, response),
        {},
        {}};
    return task;
}

void test_local_goose_dialogue_v2_submission_is_durable_and_linked()
{
    TemporaryDatabase database;
    const std::string model_sha(64, 'a');
    Harness harness(database.path, false, false, model_sha);

    const auto expected_root = make_local_goose_dialogue_v2_root_task(
        "v2-live-root", "Bonjour V2.", model_sha);
    auto root_request = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v2_root,
            "v2-live-root", "Bonjour V2."});
    const auto root_processed = harness.processor.process(harness.mailbox);
    const auto root_reply = root_request->wait();
    const auto stored_root = harness.store.find(expected_root.id);

    expect(root_processed.work_may_be_pending && root_reply.ok,
           "V2 root submission creates pending provider-free work");
    expect(stored_root && stored_root->kind == local_goose_dialogue_v2_task_kind,
           "V2 root command persists canonical V2 Task");
    expect(root_reply.body.find(expected_root.id) != std::string::npos,
           "V2 root acknowledgement returns durable Task identity");

    auto root_conflict = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v2_root,
            "v2-live-root", "Message différent."});
    const auto root_conflict_processed =
        harness.processor.process(harness.mailbox);
    const auto root_conflict_reply = root_conflict->wait();
    expect(!root_conflict_processed.work_may_be_pending
               && !root_conflict_reply.ok
               && root_conflict_reply.code == 4
               && root_conflict_reply.body.find("conflict") != std::string::npos,
           "V2 root request id is single-use across different message bytes");

    const auto canonical_root = succeeded_v2_root(
        "v2-predecessor-root", "Racine.", model_sha, "Réponse racine.");
    harness.store.save(canonical_root);

    auto missing = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v2_next,
            "v2-missing", "Suite.",
            "cognition.local-goose-dialogue.v2:" + std::string(64, 'f')});
    const auto missing_processed = harness.processor.process(harness.mailbox);
    const auto missing_reply = missing->wait();
    expect(!missing_processed.work_may_be_pending
               && !missing_reply.ok && missing_reply.code == 3
               && missing_reply.body.find("not found") != std::string::npos,
           "V2 successor rejects a missing durable predecessor");

    const auto pending_root = make_local_goose_dialogue_v2_root_task(
        "v2-pending-root", "En attente.", model_sha);
    harness.store.save(pending_root);
    auto ineligible = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v2_next,
            "v2-ineligible", "Suite.", pending_root.id});
    const auto ineligible_processed =
        harness.processor.process(harness.mailbox);
    const auto ineligible_reply = ineligible->wait();
    expect(!ineligible_processed.work_may_be_pending
               && !ineligible_reply.ok && ineligible_reply.code == 4
               && ineligible_reply.body.find("predecessor rejected")
                    != std::string::npos,
           "V2 successor requires canonical successful predecessor evidence");

    const auto expected_next = make_local_goose_dialogue_v2_successor_task(
        "v2-live-next", "Suite liée.", model_sha, canonical_root);
    auto next = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v2_next,
            "v2-live-next", "Suite liée.", canonical_root.id});
    const auto next_processed = harness.processor.process(harness.mailbox);
    const auto next_reply = next->wait();
    const auto stored_next = harness.store.find(expected_next.id);
    expect(next_processed.work_may_be_pending && next_reply.ok,
           "V2 successor submission creates pending linked work");
    expect(stored_next
               && stored_next->kind == local_goose_dialogue_v2_task_kind,
           "V2 successor is persisted with V2 Task kind");
    expect(stored_next
               && inspect_local_goose_dialogue_v2_task(*stored_next).eligible
               && inspect_local_goose_dialogue_v2_task(*stored_next)
                      .predecessor_task_id == canonical_root.id,
           "V2 successor persists canonical predecessor identity");

    auto retry = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v2_next,
            "v2-live-next", "Suite liée.", canonical_root.id});
    const auto retry_processed = harness.processor.process(harness.mailbox);
    const auto retry_reply = retry->wait();
    expect(retry_processed.work_may_be_pending && retry_reply.ok
               && retry_reply.body.find(expected_next.id) != std::string::npos,
           "exact V2 successor retry is idempotently acknowledged");

    auto successor_conflict = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v2_next,
            "v2-live-next", "Autre suite.", canonical_root.id});
    const auto successor_conflict_processed =
        harness.processor.process(harness.mailbox);
    const auto successor_conflict_reply = successor_conflict->wait();
    expect(!successor_conflict_processed.work_may_be_pending
               && !successor_conflict_reply.ok
               && successor_conflict_reply.code == 4
               && successor_conflict_reply.body.find("conflict")
                    != std::string::npos,
           "V2 successor request id conflicts on changed message bytes");
}

void test_local_goose_dialogue_v3_submission_preserves_actor_and_bridge()
{
    TemporaryDatabase database;
    const std::string model_sha(64, 'a');
    Harness harness(database.path, false, false, model_sha);

    const auto expected_root = make_local_goose_dialogue_v3_root_task(
        "v3-live-root", "human", "bertrand", "dialogue",
        "Bonjour V3.", model_sha);
    auto root_request = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v3_root,
            "v3-live-root", "Bonjour V3.", {},
            "human", "bertrand", "dialogue"});
    const auto root_processed = harness.processor.process(harness.mailbox);
    const auto root_reply = root_request->wait();
    const auto stored_root = harness.store.find(expected_root.id);

    expect(root_processed.work_may_be_pending && root_reply.ok,
           "V3 root submission creates pending provider-free work");
    expect(stored_root && stored_root->kind == local_goose_dialogue_v3_task_kind,
           "V3 root command persists canonical V3 Task");
    expect(stored_root
               && inspect_local_goose_dialogue_v3_task(*stored_root).eligible
               && inspect_local_goose_dialogue_v3_task(*stored_root).speaker_id
                      == "bertrand",
           "V3 root preserves canonical human provenance");

    const auto legacy_root = succeeded_v2_root(
        "v3-bridge-v2-root", "Ancien tour.", model_sha, "Réponse V2.");
    harness.store.save(legacy_root);

    const auto expected_bridge =
        make_local_goose_dialogue_v3_bridge_from_v2_task(
            "v3-live-bridge", "system", "sol", "observation",
            "Le système rejoint le fil.", model_sha, legacy_root);
    auto bridge_request = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v3_next,
            "v3-live-bridge", "Le système rejoint le fil.", legacy_root.id,
            "system", "sol", "observation"});
    const auto bridge_processed = harness.processor.process(harness.mailbox);
    const auto bridge_reply = bridge_request->wait();
    const auto stored_bridge = harness.store.find(expected_bridge.id);

    expect(bridge_processed.work_may_be_pending && bridge_reply.ok,
           "V3 next accepts canonical V2 predecessor as explicit bridge");
    const auto bridge_inspection = stored_bridge
        ? inspect_local_goose_dialogue_v3_task(*stored_bridge)
        : LocalGooseDialogueV3Inspection{};
    expect(bridge_inspection.eligible
               && bridge_inspection.turn_index == 1
               && bridge_inspection.root_task_id == legacy_root.id
               && bridge_inspection.predecessor_task_id == legacy_root.id
               && bridge_inspection.speaker_kind == "system"
               && bridge_inspection.speaker_id == "sol"
               && bridge_inspection.message_kind == "observation",
           "V3 bridge persists V2 root lineage and system provenance");

    auto completed_bridge = expected_bridge;
    const auto completed_bridge_inspection =
        inspect_local_goose_dialogue_v3_task(completed_bridge);
    completed_bridge.status = gaudere::work::TaskStatus::succeeded;
    completed_bridge.attempts_started = 1;
    completed_bridge.result = gaudere::work::TaskResult{
        local_goose_dialogue_v3_response_content_type,
        make_local_goose_dialogue_v3_response(
            completed_bridge_inspection, "Observation reçue."),
        {},
        {}};
    harness.store.save(completed_bridge);

    const auto expected_feedback = make_local_goose_dialogue_v3_successor_task(
        "v3-live-feedback", "system", "gaudere-runtime", "feedback",
        "Voici le retour du système.", model_sha, completed_bridge);
    auto feedback_request = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v3_next,
            "v3-live-feedback", "Voici le retour du système.",
            completed_bridge.id, "system", "gaudere-runtime", "feedback"});
    const auto feedback_processed = harness.processor.process(harness.mailbox);
    const auto feedback_reply = feedback_request->wait();
    const auto stored_feedback = harness.store.find(expected_feedback.id);

    expect(feedback_processed.work_may_be_pending && feedback_reply.ok,
           "V3 next accepts canonical V3 predecessor");
    const auto feedback_inspection = stored_feedback
        ? inspect_local_goose_dialogue_v3_task(*stored_feedback)
        : LocalGooseDialogueV3Inspection{};
    expect(feedback_inspection.eligible
               && feedback_inspection.turn_index == 2
               && feedback_inspection.root_task_id == legacy_root.id
               && feedback_inspection.predecessor_task_id == completed_bridge.id
               && feedback_inspection.speaker_id == "gaudere-runtime"
               && feedback_inspection.message_kind == "feedback",
           "V3 successor preserves mixed lineage and system feedback provenance");

    auto conflict_request = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::submit_local_goose_dialogue_v3_next,
            "v3-live-feedback", "Même request id, autre acteur.",
            completed_bridge.id, "human", "bertrand", "dialogue"});
    const auto conflict_processed = harness.processor.process(harness.mailbox);
    const auto conflict_reply = conflict_request->wait();
    expect(!conflict_processed.work_may_be_pending
               && !conflict_reply.ok
               && conflict_reply.code == 4
               && conflict_reply.body.find("conflict") != std::string::npos,
           "V3 request id conflicts when actor/message definition changes");
}

void test_preferred_dialogue_thread_serializes_v2_to_v3()
{
    TemporaryDatabase database;
    TemporaryDatabase thread_database;
    const std::string model_sha(64, 'a');
    Harness harness(
        database.path, false, false, model_sha, &thread_database.path);

    const auto legacy_root = succeeded_v2_root(
        "preferred-v2-root", "Racine.", model_sha, "Réponse racine.");
    harness.store.save(legacy_root);

    auto bind = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::bind_local_goose_dialogue_thread_head,
            "main", {}, legacy_root.id});
    const auto bind_processed = harness.processor.process(harness.mailbox);
    const auto bind_reply = bind->wait();
    expect(!bind_processed.work_may_be_pending
               && bind_reply.ok
               && bind_reply.body.find("alias=\"main\"") != std::string::npos
               && bind_reply.body.find("revision=0") != std::string::npos
               && bind_reply.body.find(legacy_root.id) != std::string::npos,
           "preferred thread bind seeds canonical successful V2 head");

    auto inspect = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::inspect_local_goose_dialogue_thread_head,
            "main"});
    const auto inspect_processed = harness.processor.process(harness.mailbox);
    const auto inspect_reply = inspect->wait();
    expect(!inspect_processed.work_may_be_pending
               && inspect_reply.ok
               && inspect_reply.body.find("revision=0") != std::string::npos,
           "preferred thread head inspection is observational");

    LiveControlCommand first_command{
        LiveControlOperation::submit_local_goose_dialogue_v3_preferred_next,
        "preferred-system-001",
        "Observation système.",
        {},
        "system",
        "sol",
        "observation",
        "main",
        std::uint64_t{0}};
    const auto expected_bridge =
        make_local_goose_dialogue_v3_bridge_from_v2_task(
            first_command.id,
            first_command.speaker_kind,
            first_command.speaker_id,
            first_command.message_kind,
            first_command.text,
            model_sha,
            legacy_root);

    auto first = harness.mailbox.submit(first_command);
    const auto first_processed = harness.processor.process(harness.mailbox);
    const auto first_reply = first->wait();
    const auto first_task = harness.store.find(expected_bridge.id);
    const auto head1 = harness.dialogue_thread_store->find("main");

    expect(first_processed.work_may_be_pending
               && first_reply.ok
               && first_task
               && head1
               && head1->revision == 1
               && head1->root_task_id == legacy_root.id
               && head1->head_task_id == expected_bridge.id,
           "preferred system send persists V3 bridge then advances head by CAS");

    auto retry = harness.mailbox.submit(first_command);
    const auto retry_processed = harness.processor.process(harness.mailbox);
    const auto retry_reply = retry->wait();
    const auto retry_head = harness.dialogue_thread_store->find("main");
    expect(retry_processed.work_may_be_pending
               && retry_reply.ok
               && retry_head
               && retry_head->revision == 1
               && retry_head->head_task_id == expected_bridge.id,
           "preferred send retry with prior expected revision is idempotent");

    auto completed_bridge = expected_bridge;
    const auto bridge_inspection =
        inspect_local_goose_dialogue_v3_task(completed_bridge);
    completed_bridge.status = gaudere::work::TaskStatus::succeeded;
    completed_bridge.attempts_started = 1;
    completed_bridge.result = gaudere::work::TaskResult{
        local_goose_dialogue_v3_response_content_type,
        make_local_goose_dialogue_v3_response(
            bridge_inspection, "Observation reçue."),
        {},
        {}};
    harness.store.save(completed_bridge);

    LiveControlCommand second_command{
        LiveControlOperation::submit_local_goose_dialogue_v3_preferred_next,
        "preferred-human-002",
        "Merci, poursuivons.",
        {},
        "human",
        "bertrand",
        "dialogue",
        "main",
        std::uint64_t{1}};
    const auto expected_second =
        make_local_goose_dialogue_v3_successor_task(
            second_command.id,
            second_command.speaker_kind,
            second_command.speaker_id,
            second_command.message_kind,
            second_command.text,
            model_sha,
            completed_bridge);

    auto second = harness.mailbox.submit(second_command);
    const auto second_processed = harness.processor.process(harness.mailbox);
    const auto second_reply = second->wait();
    const auto second_task = harness.store.find(expected_second.id);
    const auto head2 = harness.dialogue_thread_store->find("main");

    expect(second_processed.work_may_be_pending
               && second_reply.ok
               && second_task
               && head2
               && head2->revision == 2
               && head2->head_task_id == expected_second.id,
           "preferred human send advances exactly from successful V3 head");

    LiveControlCommand stale_command{
        LiveControlOperation::submit_local_goose_dialogue_v3_preferred_next,
        "preferred-stale-003",
        "Je pars d'une vieille révision.",
        {},
        "system",
        "sol",
        "feedback",
        "main",
        std::uint64_t{0}};
    auto stale = harness.mailbox.submit(stale_command);
    const auto stale_processed = harness.processor.process(harness.mailbox);
    const auto stale_reply = stale->wait();
    expect(!stale_processed.work_may_be_pending
               && !stale_reply.ok
               && stale_reply.code == 4
               && stale_reply.body.find("revision conflict")
                    != std::string::npos
               && !harness.store.find_by_idempotency_key(
                    std::string{local_goose_dialogue_v3_task_prefix}
                    + "request-id:" + sha256_hex(stale_command.id)),
           "stale preferred send fails before creating a dialogue Task");
}

void test_dialogue_completion_feed_is_bounded_and_sequential()
{
    TemporaryDatabase database;
    TemporaryDatabase completion_database;
    Harness harness(
        database.path, false, false, {}, nullptr, &completion_database.path);

    const std::string model_sha(64, 'a');
    const auto first_task = succeeded_v2_root(
        "feed-root-001", "Premier.", model_sha, "Réponse un.");
    const auto second_task = succeeded_v2_root(
        "feed-root-002", "Second.", model_sha, "Réponse deux.");
    const auto first_event = make_local_goose_dialogue_completion_event(
        "main", 0, first_task, 1000);
    const auto second_event = make_local_goose_dialogue_completion_event(
        "main", 1, second_task, 2000);
    expect(
        harness.dialogue_completion_store->append_for_revision(first_event).result
            == LocalGooseDialogueCompletionFeedResult::accepted
        && harness.dialogue_completion_store->append_for_revision(second_event).result
            == LocalGooseDialogueCompletionFeedResult::accepted,
        "completion feed fixtures append in revision order");

    auto next1 = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::inspect_local_goose_dialogue_completion,
            "sol"});
    const auto next1_processed = harness.processor.process(harness.mailbox);
    const auto next1_reply = next1->wait();
    expect(next1_processed.processed == 1
               && !next1_processed.work_may_be_pending
               && next1_reply.ok
               && next1_reply.body.find("pending=true") != std::string::npos
               && next1_reply.body.find("sequence=1") != std::string::npos
               && next1_reply.body.find(first_event.task_id) != std::string::npos
               && next1_reply.body.find("Réponse un.") != std::string::npos,
           "completion next returns first unacknowledged event without dispatch");

    auto skip = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::acknowledge_local_goose_dialogue_completion,
            "sol", "2"});
    const auto skip_processed = harness.processor.process(harness.mailbox);
    const auto skip_reply = skip->wait();
    expect(!skip_processed.work_may_be_pending
               && !skip_reply.ok && skip_reply.code == 4
               && skip_reply.body.find("would skip") != std::string::npos,
           "completion acknowledgement cannot skip first event");

    auto ack1 = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::acknowledge_local_goose_dialogue_completion,
            "sol", "1"});
    const auto ack1_processed = harness.processor.process(harness.mailbox);
    const auto ack1_reply = ack1->wait();
    expect(!ack1_processed.work_may_be_pending
               && ack1_reply.ok
               && ack1_reply.body.find("result=accepted") != std::string::npos
               && ack1_reply.body.find("last_sequence=1") != std::string::npos,
           "completion acknowledgement advances exactly one event");

    auto duplicate = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::acknowledge_local_goose_dialogue_completion,
            "sol", "1"});
    static_cast<void>(harness.processor.process(harness.mailbox));
    const auto duplicate_reply = duplicate->wait();
    expect(duplicate_reply.ok
               && duplicate_reply.body.find("result=duplicate")
                    != std::string::npos,
           "completion acknowledgement retry is idempotent");

    auto next2 = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::inspect_local_goose_dialogue_completion,
            "sol"});
    static_cast<void>(harness.processor.process(harness.mailbox));
    const auto next2_reply = next2->wait();
    expect(next2_reply.ok
               && next2_reply.body.find("sequence=2") != std::string::npos
               && next2_reply.body.find(second_event.task_id)
                    != std::string::npos
               && next2_reply.body.find("Réponse deux.") != std::string::npos,
           "completion next advances only after acknowledgement");

    auto ack2 = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::acknowledge_local_goose_dialogue_completion,
            "sol", "2"});
    static_cast<void>(harness.processor.process(harness.mailbox));
    expect(ack2->wait().ok,
           "completion second event acknowledgement succeeds");

    auto empty = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::inspect_local_goose_dialogue_completion,
            "sol"});
    const auto empty_processed = harness.processor.process(harness.mailbox);
    const auto empty_reply = empty->wait();
    expect(!empty_processed.work_may_be_pending
               && empty_reply.ok
               && empty_reply.body.find("pending=false") != std::string::npos,
           "completion next reports caught-up consumer without side effects");
}

void test_dialogue_responder_requires_explicit_capability()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);

    LiveControlCommand command;
    command.operation =
        LiveControlOperation::create_local_goose_dialogue_responder_lease;
    command.id = "lease-disabled";
    command.thread_alias = "main";
    command.speaker_id = "sol";
    command.message_kind = "feedback";
    command.text = "Bounded responder proof";
    command.responder_max_system_turns = 1;
    command.responder_ttl_ms = 60000;
    command.responder_min_interval_ms = 0;

    auto pending = harness.mailbox.submit(command);
    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();

    expect(processed.processed == 1
               && !processed.work_may_be_pending
               && !reply.ok
               && reply.code == 4
               && reply.body.find("responder capability is not enabled")
                    != std::string::npos,
           "responder control is explicitly disabled without injected dispatcher");
    expect(!harness.store.has_active(),
           "disabled responder control creates no durable Task");
}

void test_inspect_reads_durable_task_without_submission()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);

    auto submit = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_echo,
                           "inspect-me", "persisted"});
    static_cast<void>(harness.processor.process(harness.mailbox));
    static_cast<void>(submit->wait());

    auto inspect = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::inspect_task,
                           "inspect-me", {}});
    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = inspect->wait();

    expect(processed.processed == 1 && !processed.work_may_be_pending,
           "inspect does not itself request dispatch");
    expect(reply.ok && reply.body.find("id=\"inspect-me\"") != std::string::npos
               && reply.body.find("status=pending") != std::string::npos,
           "inspect returns the durable Task report");
}

void test_budget_status_is_observational_and_live()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);

    auto empty_request = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::inspect_budget, "openai", {}});
    const auto empty_processed = harness.processor.process(harness.mailbox);
    const auto empty = empty_request->wait();

    expect(empty_processed.processed == 1 && !empty_processed.work_may_be_pending,
           "budget inspection never requests task dispatch");
    expect(empty.ok
               && empty.body.find("provider_enabled=false") != std::string::npos
               && empty.body.find("max_total=12") != std::string::npos
               && empty.body.find("total_used=0") != std::string::npos
               && empty.body.find("next_new_call=available") != std::string::npos,
           "empty live budget status reports bootstrap limits and availability");

    const auto now = std::chrono::system_clock::now();
    expect(harness.budget_store.consume(
               std::string(OpenAIActivation::bootstrap_budget_scope()),
               "test-permit", now, OpenAIActivation::bootstrap_budget_policy())
               == gaudere::budget::ConsumeResult::accepted,
           "budget status test consumes one synthetic durable permit");

    auto used_request = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::inspect_budget, "openai", {}});
    static_cast<void>(harness.processor.process(harness.mailbox));
    const auto used = used_request->wait();

    expect(used.ok
               && used.body.find("total_used=1") != std::string::npos
               && used.body.find("in_window_used=1") != std::string::npos
               && used.body.find("remaining_total=11") != std::string::npos
               && used.body.find("next_new_call=cooldown") != std::string::npos,
           "live budget status observes durable consumption without spending another permit");
}

void test_duplicate_preserves_original_definition()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);

    auto first = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_echo,
                           "same", "first"});
    static_cast<void>(harness.processor.process(harness.mailbox));
    static_cast<void>(first->wait());

    auto second = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_echo,
                           "same", "different"});
    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = second->wait();
    const auto task = harness.store.find("same");

    expect(!reply.ok && reply.code == 4 && !processed.work_may_be_pending,
           "different payload for the same task id is rejected without dispatch");
    expect(task && task->input == "first",
           "rejected reuse preserves the immutable original task definition");

    auto same = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::submit_echo,
                           "same", "first"});
    const auto exact = harness.processor.process(harness.mailbox);
    const auto same_reply = same->wait();
    expect(same_reply.ok && exact.work_may_be_pending,
           "exact pending replay is acknowledged and re-wakes dispatcher");
}

void test_local_goose_stimulus_requires_explicit_capability()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::stimulate_local_goose_cycle,
            "recheck-disabled", {}});
    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();

    expect(processed.processed == 1
               && !processed.local_goose_cycle_may_have_changed,
           "disabled Local Goose stimulus changes no cycle scheduling state");
    expect(!reply.ok && reply.code == 4
               && reply.body.find("not enabled") != std::string::npos,
           "Local Goose stimulus is rejected until a bounded worker handler is installed");
}

void test_local_goose_stimulus_runs_only_on_worker_callback()
{
    TemporaryDatabase database;
    gaudere::persistence::sqlite::TaskStore store(database.path.string());
    gaudere::persistence::sqlite::BudgetStore budget_store(
        database.path.string());
    gaudere::work::Runtime runtime(
        store, [] { return std::chrono::system_clock::now(); });
    runtime.recover();

    std::string observed_request;
    LiveControlProcessor processor(
        runtime, store, budget_store,
        OpenAIActivation::bootstrap_budget_policy(), false, nullptr, {},
        [&](const std::string& request_id) {
            observed_request = request_id;
            return LiveControlReply{true, 0, "result=consumed\n"};
        });
    LiveControlMailbox mailbox;

    auto pending = mailbox.submit(
        LiveControlCommand{
            LiveControlOperation::stimulate_local_goose_cycle,
            "recheck-worker-001", {}});
    const auto processed = processor.process(mailbox);
    const auto reply = pending->wait();

    expect(processed.processed == 1
               && processed.local_goose_cycle_may_have_changed
               && !processed.work_may_be_pending
               && !processed.wake_deadline_may_have_changed,
           "stimulus callback requests conservative cycle refresh only");
    expect(observed_request == "recheck-worker-001",
           "sole worker callback receives exactly the bounded request identity");
    expect(reply.ok && reply.code == 0
               && reply.body == "result=consumed\n",
           "worker callback owns the complete stimulus reply");
}

void test_wake_commands_require_explicit_capability_activation()
{
    TemporaryDatabase database;
    Harness harness(database.path, false);
    auto pending = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::accept_wake,
                           "source-disabled", {}});
    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();

    expect(processed.processed == 1
               && !processed.work_may_be_pending
               && !processed.wake_deadline_may_have_changed,
           "disabled wake command changes no worker scheduling state");
    expect(!reply.ok && reply.code == 4
               && reply.body.find("not enabled") != std::string::npos,
           "wake command is explicitly rejected while capability flag is absent");
}

void test_stop_source_is_permanently_ineligible()
{
    TemporaryDatabase database;
    Harness harness(database.path, false, true);
    harness.store.save(reflection_source(
        "stop-source",
        "{\"decision\":\"stop\",\"reason\":\"Complete.\","
        "\"schema\":\"gaudere.cognition.decision.v1\"}"));
    auto pending = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::accept_wake,
                           "stop-source", {}});
    const auto processed = harness.processor.process(harness.mailbox);
    const auto reply = pending->wait();

    expect(!reply.ok && reply.code == 4
               && reply.body.find("source_ineligible") != std::string::npos,
           "durable stop decision cannot be accepted as a wake source");
    expect(!processed.wake_deadline_may_have_changed
               && !harness.explicit_wake.find("stop-source"),
           "ineligible stop result creates no deadline or wake row");
}

void test_accept_inspect_revoke_wake_lifecycle()
{
    TemporaryDatabase database;
    Harness harness(database.path, false, true);
    harness.store.save(reflection_source(
        "wake-source",
        "{\"decision\":\"propose_wake\","
        "\"reason\":\"Revisit once.\","
        "\"schema\":\"gaudere.cognition.decision.v1\","
        "\"wake_after_seconds\":900}"));

    auto accept = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::accept_wake,
                           "wake-source", {}});
    const auto accepted = harness.processor.process(harness.mailbox);
    const auto accepted_reply = accept->wait();
    expect(accepted.wake_deadline_may_have_changed
               && !accepted.work_may_be_pending
               && accepted_reply.ok
               && accepted_reply.body.find("acceptance=accepted")
                    != std::string::npos
               && accepted_reply.body.find("status=scheduled")
                    != std::string::npos,
           "explicit acceptance returns complete durable scheduled report");

    auto duplicate = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::accept_wake,
                           "wake-source", {}});
    static_cast<void>(harness.processor.process(harness.mailbox));
    expect(duplicate->wait().body.find("acceptance=duplicate")
               != std::string::npos,
           "duplicate live acceptance is observable and idempotent");

    auto inspect = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::inspect_wake,
                           "wake-source", {}});
    const auto inspected = harness.processor.process(harness.mailbox);
    const auto inspected_reply = inspect->wait();
    expect(!inspected.wake_deadline_may_have_changed
               && inspected_reply.ok
               && inspected_reply.body.find("source_id=\"wake-source\"")
                    != std::string::npos,
           "wake inspection is observational through the sole worker");

    auto revoke = harness.mailbox.submit(
        LiveControlCommand{LiveControlOperation::revoke_wake,
                           "wake-source", "operator request"});
    const auto revoked = harness.processor.process(harness.mailbox);
    const auto revoked_reply = revoke->wait();
    expect(revoked.wake_deadline_may_have_changed
               && revoked_reply.ok
               && revoked_reply.body.find("revocation=revoked")
                    != std::string::npos
               && revoked_reply.body.find("terminal_reason=\"operator request\"")
                    != std::string::npos,
           "pre-due live revocation is terminal and completely reported");
}

} // namespace

int main()
{
    test_echo_submission_is_durable();
    test_openai_submission_requires_activated_provider();
    test_openai_submission_uses_bounded_task_factory();
    test_reflection_submission_requires_activated_provider();
    test_reflection_submission_is_bounded_and_explicit();
    test_local_goose_dialogue_requires_explicit_capability();
    test_local_goose_dialogue_submission_is_durable_and_idempotent();
    test_local_goose_dialogue_v2_submission_is_durable_and_linked();
    test_local_goose_dialogue_v3_submission_preserves_actor_and_bridge();
    test_preferred_dialogue_thread_serializes_v2_to_v3();
    test_dialogue_completion_feed_is_bounded_and_sequential();
    test_dialogue_responder_requires_explicit_capability();
    test_inspect_reads_durable_task_without_submission();
    test_budget_status_is_observational_and_live();
    test_duplicate_preserves_original_definition();
    test_local_goose_stimulus_requires_explicit_capability();
    test_local_goose_stimulus_runs_only_on_worker_callback();
    test_wake_commands_require_explicit_capability_activation();
    test_stop_source_is_permanently_ineligible();
    test_accept_inspect_revoke_wake_lifecycle();

    if (failures != 0) {
        std::cerr << failures << " test(s) failed\n";
        return 1;
    }
    std::cout << "All live control processor tests passed\n";
    return 0;
}
