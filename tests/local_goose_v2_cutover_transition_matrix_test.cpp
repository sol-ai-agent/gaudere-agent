#include "LocalGooseV2CutoverModel.hpp"

#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

// Tests the real, SOURCE-ONLY transition calculator. No JSON, SQLite,
// provider, TaskStore, sidecar or filesystem operation is involved here.
namespace {
using namespace gaudere_agent;
using Phase = LocalGooseV2CutoverPhase;
using Event = LocalGooseV2CutoverEvent;
using Result = LocalGooseV2CutoverResult;
using Record = LocalGooseV2CutoverRecord;
using Step = LocalGooseV2CutoverStep;

Record proposal()
{
    Record out;
    out.candidate_id = std::string(local_goose_v2_cutover_candidate_prefix)
        + std::string(64, 'a');
    out.v2_task_id = std::string(local_goose_cycle_v2_task_prefix)
        + std::string(64, 'b');
    out.v2_input_sha256 = std::string(64, 'c');
    assert(valid_local_goose_v2_cutover_record(out));
    return out;
}

bool same(const Record& a, const Record& b)
{
    return a.candidate_id == b.candidate_id
        && a.v2_task_id == b.v2_task_id
        && a.v2_input_sha256 == b.v2_input_sha256
        && a.revision == b.revision
        && a.fence_epoch == b.fence_epoch
        && a.phase == b.phase;
}

Record advance(const Record& before, const Event event,
               const std::uint64_t epoch,
               const std::string& receipt_id = {},
               const std::string& receipt_sha = {})
{
    const auto step = simulate_local_goose_v2_cutover(
        before, event, before.revision, epoch, receipt_id, receipt_sha);
    assert(step.result == Result::accepted && step.record);
    const auto& after = *step.record;
    assert(valid_local_goose_v2_cutover_record(after));
    assert(after.revision == before.revision + 1);
    assert(after.candidate_id == before.candidate_id);
    assert(after.v2_task_id == before.v2_task_id);
    assert(after.v2_input_sha256 == before.v2_input_sha256);
    return after;
}

void invalid_records_are_rejected()
{
    const auto orig = proposal();
    std::vector<Record> invalid;
    auto r = orig;
    r.candidate_id = "not-a-candidate";
    invalid.push_back(r);
    r = orig;
    r.v2_input_sha256 = std::string(64, 'Z');
    invalid.push_back(r);
    r = orig;
    r.v2_task_id = std::string(local_goose_cycle_v2_task_prefix)
        + std::string(63, 'b');
    invalid.push_back(r);
    r = orig;
    r.revision = 1; // proposal must have revision zero
    invalid.push_back(r);
    r = orig;
    r.fence_epoch = 42; // proposal is never fenced
    invalid.push_back(r);
    r = orig;
    r.phase = Phase::published; // cannot publish without freeze
    invalid.push_back(r);
    r = orig;
    r.phase = Phase::fenced;
    r.revision = 1;
    r.fence_epoch = 0; // a fence requires an epoch
    invalid.push_back(r);
    r.fence_epoch = std::numeric_limits<std::uint64_t>::max();
    invalid.push_back(r);
    r = orig;
    r.phase = Phase::aborted;
    r.revision = 3; // abort is only pre-freeze
    r.fence_epoch = 42;
    invalid.push_back(r);
    r = orig;
    r.phase = Phase::quarantined;
    r.revision = 4;
    r.fence_epoch = 0;
    invalid.push_back(r);

    for (const auto& bad : invalid) {
        assert(!valid_local_goose_v2_cutover_record(bad));
        const auto step = simulate_local_goose_v2_cutover(
            bad, Event::fence_v1, bad.revision, 42);
        assert(step.result == Result::invalid && !step.record);
    }
}

void explicit_crash_and_replay_gates(const Record& proposed,
                                     const Record& fenced,
                                     const Record& frozen,
                                     const Record& published,
                                     const Record& aborted_from_fence)
{
    const auto fence_replay = simulate_local_goose_v2_cutover(
        fenced, Event::fence_v1, proposed.revision, 42);
    assert(fence_replay.result == Result::duplicate);
    assert(fence_replay.record && same(*fence_replay.record, fenced));

    const auto stale_lease = simulate_local_goose_v2_cutover(
        fenced, Event::freeze_identity, fenced.revision, 41);
    assert(stale_lease.result == Result::conflict && !stale_lease.record);

    const auto bad_receipt = simulate_local_goose_v2_cutover(
        frozen, Event::confirm_publish, frozen.revision, 42,
        frozen.v2_task_id, std::string(64, '0'));
    assert(bad_receipt.result == Result::invalid && !bad_receipt.record);

    const auto publish_replay = simulate_local_goose_v2_cutover(
        published, Event::confirm_publish, frozen.revision, 42,
        published.v2_task_id, published.v2_input_sha256);
    assert(publish_replay.result == Result::duplicate
           && publish_replay.record
           && same(*publish_replay.record, published));

    const auto stale_publish = simulate_local_goose_v2_cutover(
        published, Event::confirm_publish, frozen.revision, 43,
        published.v2_task_id, published.v2_input_sha256);
    assert(stale_publish.result == Result::conflict && !stale_publish.record);

    const auto freeze_abort = simulate_local_goose_v2_cutover(
        frozen, Event::abort_pre_freeze, frozen.revision, 42);
    assert(freeze_abort.result == Result::invalid && !freeze_abort.record);

    const auto terminal_abort = simulate_local_goose_v2_cutover(
        aborted_from_fence, Event::fence_v1, aborted_from_fence.revision, 42);
    assert(terminal_abort.result == Result::invalid && !terminal_abort.record);

    const auto epoch_overflow = simulate_local_goose_v2_cutover(
        proposed, Event::fence_v1, proposed.revision,
        std::numeric_limits<std::uint64_t>::max());
    assert(epoch_overflow.result == Result::invalid && !epoch_overflow.record);
}

void exhaustive_state_matrix(const std::vector<Record>& states)
{
    constexpr std::array<Event, 5> events{
        Event::fence_v1, Event::freeze_identity, Event::confirm_publish,
        Event::abort_pre_freeze, Event::quarantine
    };
    constexpr std::array<std::uint64_t, 7> epochs{
        0, 1, 41, 42, 43,
        static_cast<std::uint64_t>(std::numeric_limits<std::int64_t>::max()),
        std::numeric_limits<std::uint64_t>::max()
    };
    std::uint64_t total = 0, accepted = 0, duplicates = 0;
    std::uint64_t conflicts = 0, invalids = 0;
    for (const auto& state : states) {
        assert(valid_local_goose_v2_cutover_record(state));
        const std::array<std::uint64_t, 5> revisions{
            0, state.revision == 0 ? 0 : state.revision - 1,
            state.revision, state.revision + 1, 999
        };
        const std::array<std::pair<std::string, std::string>, 6> receipts{{
            {"", ""},
            {state.v2_task_id, state.v2_input_sha256},
            {"incorrect-id", state.v2_input_sha256},
            {state.v2_task_id, std::string(64, '0')},
            {state.v2_task_id, ""},
            {"", state.v2_input_sha256}
        }};
        for (const auto event : events)
        for (const auto revision : revisions)
        for (const auto epoch : epochs)
        for (const auto& receipt : receipts) {
            const Step step = simulate_local_goose_v2_cutover(
                state, event, revision, epoch, receipt.first, receipt.second);
            ++total;
            if (step.result == Result::accepted) {
                ++accepted;
                assert(step.record);
                const auto& next = *step.record;
                assert(valid_local_goose_v2_cutover_record(next));
                assert(next.revision == state.revision + 1);
                assert(next.candidate_id == state.candidate_id);
                assert(next.v2_task_id == state.v2_task_id);
                assert(next.v2_input_sha256 == state.v2_input_sha256);
                assert(revision == state.revision);
                assert(state.phase != Phase::aborted
                       && state.phase != Phase::quarantined);
                if (state.phase != Phase::proposal)
                    assert(next.fence_epoch == state.fence_epoch
                           && epoch == state.fence_epoch);
                if (event != Event::confirm_publish)
                    assert(receipt.first.empty() && receipt.second.empty());
                if (next.phase == Phase::published) {
                    assert(state.phase == Phase::frozen);
                    assert(event == Event::confirm_publish);
                    assert(receipt.first == state.v2_task_id);
                    assert(receipt.second == state.v2_input_sha256);
                }
                if (next.phase == Phase::aborted)
                    assert(event == Event::abort_pre_freeze
                           && (state.phase == Phase::proposal
                               || state.phase == Phase::fenced));
                if (next.phase == Phase::frozen)
                    assert(state.phase == Phase::fenced
                           && event == Event::freeze_identity);
                if (next.phase == Phase::quarantined)
                    assert(event == Event::quarantine);
                if (next.phase == Phase::fenced)
                    assert(state.phase == Phase::proposal
                           && event == Event::fence_v1
                           && epoch > 0);
            } else if (step.result == Result::duplicate) {
                ++duplicates;
                assert(step.record && same(*step.record, state));
                assert(revision + 1 == state.revision);
                assert(epoch == state.fence_epoch);
                if (state.phase == Phase::published) {
                    assert(event == Event::confirm_publish);
                    assert(receipt.first == state.v2_task_id
                           && receipt.second == state.v2_input_sha256);
                }
                if (state.phase == Phase::fenced)
                    assert(event == Event::fence_v1);
                if (state.phase == Phase::frozen)
                    assert(event == Event::freeze_identity);
                if (state.phase == Phase::aborted)
                    assert(event == Event::abort_pre_freeze);
                if (state.phase == Phase::quarantined)
                    assert(event == Event::quarantine);
            } else {
                assert(!step.record);
                if (step.result == Result::conflict) ++conflicts;
                else {
                    assert(step.result == Result::invalid);
                    ++invalids;
                }
            }
        }
    }
    assert(total > 5000 && accepted > 0 && duplicates > 0
           && conflicts > 0 && invalids > 0);
    std::cout << "CUTOVER_SOURCE_ONLY_MATRIX_PASS cases=" << total
              << " accepted=" << accepted
              << " duplicate=" << duplicates
              << " conflict=" << conflicts
              << " invalid=" << invalids << "\n";
}
} // namespace

int main()
{
    const auto p = proposal();
    const auto f = advance(p, Event::fence_v1, 42);
    assert(f.phase == Phase::fenced && f.fence_epoch == 42);
    const auto frozen = advance(f, Event::freeze_identity, 42);
    assert(frozen.phase == Phase::frozen);
    const auto pub = advance(frozen, Event::confirm_publish, 42,
                             frozen.v2_task_id, frozen.v2_input_sha256);
    assert(pub.phase == Phase::published);
    const auto pre_abort = advance(p, Event::abort_pre_freeze, 0);
    const auto post_fence_abort = advance(f, Event::abort_pre_freeze, 42);
    const auto qf = advance(f, Event::quarantine, 42);
    const auto qfreeze = advance(frozen, Event::quarantine, 42);
    const auto qpub = advance(pub, Event::quarantine, 42);
    invalid_records_are_rejected();
    explicit_crash_and_replay_gates(p, f, frozen, pub, post_fence_abort);
    exhaustive_state_matrix({
        p, f, frozen, pub, pre_abort, post_fence_abort,
        qf, qfreeze, qpub
    });
    return 0;
}
