AM_CPPFLAGS = -I$(top_srcdir)/src $(GAUDERE_CFLAGS) $(JSON_CFLAGS) $(CURL_CFLAGS)

check_PROGRAMS = \
	autonomous_cognition_stale_refresh_test \
	bounded_reflection_test \
	curl_http_transport_test \
	explicit_wake_integration_test \
	explicit_wake_test \
	file_secret_source_test \
	gaudere_chat_test \
	live_control_test \
	live_control_processor_test \
	local_goose_dialogue_test \
	local_goose_dialogue_v2_test \
	local_goose_dialogue_v3_test \
	local_goose_dialogue_v3_handler_test \
	local_goose_dialogue_thread_store_test \
	local_goose_dialogue_completion_feed_test \
	local_goose_dialogue_responder_store_test \
	local_goose_dialogue_responder_dispatcher_test \
	local_goose_dialogue_v2_handler_test \
	local_goose_dialogue_handler_test \
	local_goose_settled_inspection_test \
	local_goose_cycle_v2_test \
	local_goose_v2_bridge_proof_test \
	local_goose_v2_cutover_model_test \
	local_goose_v2_cutover_transition_matrix_test \
	local_goose_cycle_memory_test \
	local_goose_cycle_stimulus_service_test \
	local_goose_cycle_stimulus_store_test \
	local_wait_handler_test \
	openai_activation_test \
	openai_json_schema_transport_test \
	openai_one_shot_test \
	openai_responses_hardening_test \
	openai_responses_provider_test \
	provider_task_handler_test \
	provider_usage_durability_test \
	resume_after_wake_structured_normalization_test \
	resume_after_wake_test \
	state_lock_test \
	task_dispatcher_test \
	task_executor_test \
	task_report_test \
	wake_intent_adversarial_test \
	wake_status_test \
	work_controller_test
TESTS = m4-agent-no-ci-gate-test.sh m4-integrated-pair-source-test.sh m4-ci-toolchain-source-contract-test.sh m4-evidence-readiness-test.sh m4-main-source-gate-test.sh m4-forgejo-static-policy-test.sh m3-offline-build-test.sh m2-source-snapshot-test.sh fedora-target-build-contract-test.sh m2-source-pair-preflight-test.sh fedora-runtime-abi-preflight-test.sh smoke.sh image_provenance_validator_test.sh schema_v4_provenance_integration_test.sh schema_v4_staged_deployment_test.sh $(check_PROGRAMS)
EXTRA_DIST = \
	m4-agent-no-ci-gate-test.py \
	m4-agent-no-ci-gate-test.sh \
	m4-integrated-pair-source-test.py \
	m4-integrated-pair-source-test.sh \
	m4-ci-toolchain-source-contract-test.py \
	m4-ci-toolchain-source-contract-test.sh \
	m4-evidence-readiness-test.py \
	m4-evidence-readiness-test.sh \
	m4-main-source-gate-test.py \
	m4-main-source-gate-test.sh \
	m4-forgejo-static-policy-test.py \
	m4-forgejo-static-policy-test.sh \
	m3-offline-build-test.py \
	m3-offline-build-test.sh \
	m2-source-snapshot-test.py \
	m2-source-snapshot-test.sh \
	fedora-target-build-contract-test.py \
	fedora-target-build-contract-test.sh \
	fedora-runtime-abi-preflight-test.py \
	fedora-runtime-abi-preflight-test.sh \
	m2-source-pair-preflight-test.py \
	m2-source-pair-preflight-test.sh \
	first_production_reflection_validator_test.sh \
	image_provenance_validator_test.sh \
	schema_v4_provenance_integration_test.sh \
	schema_v4_staged_deployment_test.sh \
	schema_v4_migration_copy_validator_test.sh \
	smoke.sh

autonomous_cognition_stale_refresh_test_SOURCES = \
	autonomous_cognition_stale_refresh_test.cpp \
	../src/AutonomousCognitionStaleRefresh.cpp \
	../src/AutonomousCognitionStaleRefresh.hpp \
	../src/AutonomousCognitionProviderGate.cpp \
	../src/AutonomousCognitionProviderGate.hpp \
	../src/AutonomousCognitionPulseStore.cpp \
	../src/AutonomousCognitionPulseStore.hpp \
	../src/CurrentCognitionCycle.cpp \
	../src/CurrentCognitionCycle.hpp \
	../src/CurrentCognitionTaskInspection.cpp \
	../src/CurrentCognitionTaskInspection.hpp \
	../src/ResumeContextSnapshot.cpp \
	../src/ResumeContextSnapshotInspection.cpp \
	../src/ResumeContextSnapshot.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
autonomous_cognition_stale_refresh_test_LDADD = \
	$(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

bounded_reflection_test_SOURCES = \
	bounded_reflection_test.cpp \
	../src/BoundedReflection.cpp \
	../src/BoundedReflection.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
bounded_reflection_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

curl_http_transport_test_SOURCES = \
	curl_http_transport_test.cpp \
	../src/CurlHttpTransport.cpp \
	../src/CurlHttpTransport.hpp \
	../src/HttpTransport.hpp
curl_http_transport_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) $(CURL_LIBS)

explicit_wake_test_SOURCES = \
	explicit_wake_test.cpp \
	../src/ExplicitWake.cpp \
	../src/ExplicitWake.hpp \
	../src/WakeSourceDecision.cpp \
	../src/WakeSourceDecision.hpp
explicit_wake_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

explicit_wake_integration_test_SOURCES = \
	explicit_wake_integration_test.cpp \
	../src/BoundedReflection.cpp \
	../src/BoundedReflection.hpp \
	../src/ExplicitWake.cpp \
	../src/ExplicitWake.hpp \
	../src/WakeSourceDecision.cpp \
	../src/WakeSourceDecision.hpp \
	../src/LiveControl.cpp \
	../src/LiveControl.hpp \
	../src/LiveControlProcessor.cpp \
	../src/LiveControlProcessor.hpp \
	../src/LocalGooseDialoguePreferredSubmitter.cpp \
	../src/LocalGooseDialoguePreferredSubmitter.hpp \
	../src/LocalGooseDialogueResponder.cpp \
	../src/LocalGooseDialogueResponder.hpp \
	../src/LocalGooseDialogueResponderDispatcher.cpp \
	../src/LocalGooseDialogueResponderDispatcher.hpp \
	../src/LocalGooseDialogueResponderStore.cpp \
	../src/LocalGooseDialogueResponderStore.hpp \
	../src/LocalGooseDialogueCompletionFeed.cpp \
	../src/LocalGooseDialogueCompletionFeed.hpp \
	../src/LocalGooseDialogueThreadStore.cpp \
	../src/LocalGooseDialogueThreadStore.hpp \
	../src/LocalGooseDialogue.cpp \
	../src/LocalGooseDialogue.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/LocalEchoHandler.cpp \
	../src/LocalEchoHandler.hpp \
	../src/OpenAITask.cpp \
	../src/OpenAITask.hpp \
	../src/TaskDispatcher.cpp \
	../src/TaskDispatcher.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp \
	../src/TaskReport.cpp \
	../src/TaskReport.hpp \
	../src/WorkController.cpp \
	../src/WorkController.hpp
explicit_wake_integration_test_LDADD = \
	$(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

file_secret_source_test_SOURCES = \
	file_secret_source_test.cpp \
	../src/FileSecretSource.cpp \
	../src/FileSecretSource.hpp \
	../src/SecretSource.hpp
file_secret_source_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

gaudere_chat_test_SOURCES = \
	gaudere_chat_test.cpp \
	../src/GaudereChat.cpp \
	../src/GaudereChat.hpp \
	../src/GaudereChatInput.hpp \
	../src/LiveControl.hpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
gaudere_chat_test_LDADD = $(JSON_LIBS)

live_control_test_SOURCES = \
	live_control_test.cpp \
	../src/LiveControl.cpp \
	../src/LiveControl.hpp
live_control_test_LDADD = $(JSON_LIBS)

live_control_processor_test_SOURCES = \
	live_control_processor_test.cpp \
	../src/BoundedReflection.cpp \
	../src/BoundedReflection.hpp \
	../src/ExplicitWake.cpp \
	../src/ExplicitWake.hpp \
	../src/WakeSourceDecision.cpp \
	../src/WakeSourceDecision.hpp \
	../src/LiveControl.cpp \
	../src/LiveControl.hpp \
	../src/LiveControlProcessor.cpp \
	../src/LiveControlProcessor.hpp \
	../src/LocalGooseDialoguePreferredSubmitter.cpp \
	../src/LocalGooseDialoguePreferredSubmitter.hpp \
	../src/LocalGooseDialogueResponder.cpp \
	../src/LocalGooseDialogueResponder.hpp \
	../src/LocalGooseDialogueResponderDispatcher.cpp \
	../src/LocalGooseDialogueResponderDispatcher.hpp \
	../src/LocalGooseDialogueResponderStore.cpp \
	../src/LocalGooseDialogueResponderStore.hpp \
	../src/LocalGooseDialogueCompletionFeed.cpp \
	../src/LocalGooseDialogueCompletionFeed.hpp \
	../src/LocalGooseDialogueThreadStore.cpp \
	../src/LocalGooseDialogueThreadStore.hpp \
	../src/LocalGooseDialogue.cpp \
	../src/LocalGooseDialogue.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/LocalEchoHandler.cpp \
	../src/LocalEchoHandler.hpp \
	../src/OpenAITask.cpp \
	../src/OpenAITask.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp \
	../src/TaskReport.cpp \
	../src/TaskReport.hpp
live_control_processor_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

local_goose_dialogue_test_SOURCES = \
	local_goose_dialogue_test.cpp \
	../src/LocalGooseDialogue.cpp \
	../src/LocalGooseDialogue.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_dialogue_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

local_goose_dialogue_v2_test_SOURCES = \
	local_goose_dialogue_v2_test.cpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_dialogue_v2_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

local_goose_dialogue_v3_test_SOURCES = \
	local_goose_dialogue_v3_test.cpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_dialogue_v3_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

local_goose_dialogue_v3_handler_test_SOURCES = \
	local_goose_dialogue_v3_handler_test.cpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/LocalGooseDialogueV3Handler.cpp \
	../src/LocalGooseDialogueV3Handler.hpp \
	../src/LocalGooseRunner.cpp \
	../src/LocalGooseRunner.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
local_goose_dialogue_v3_handler_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)
local_goose_dialogue_v3_handler_test_LDFLAGS = -pthread

local_goose_dialogue_thread_store_test_SOURCES = \
	local_goose_dialogue_thread_store_test.cpp \
	../src/LocalGooseDialogueThreadStore.cpp \
	../src/LocalGooseDialogueThreadStore.hpp
local_goose_dialogue_thread_store_test_LDADD = $(JSON_LIBS) -lsqlite3

local_goose_dialogue_completion_feed_test_SOURCES = \
	local_goose_dialogue_completion_feed_test.cpp \
	../src/LocalGooseDialogueCompletionFeed.cpp \
	../src/LocalGooseDialogueCompletionFeed.hpp \
	../src/LocalGooseDialogueThreadStore.cpp \
	../src/LocalGooseDialogueThreadStore.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_dialogue_completion_feed_test_LDADD = \
	$(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

local_goose_dialogue_responder_store_test_SOURCES = \
	local_goose_dialogue_responder_store_test.cpp \
	../src/LocalGooseDialogueResponder.cpp \
	../src/LocalGooseDialogueResponder.hpp \
	../src/LocalGooseDialogueResponderStore.cpp \
	../src/LocalGooseDialogueResponderStore.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_dialogue_responder_store_test_LDADD = \
	$(JSON_LIBS) -lsqlite3

local_goose_dialogue_responder_dispatcher_test_SOURCES = \
	local_goose_dialogue_responder_dispatcher_test.cpp \
	../src/LocalGooseDialogueCompletionFeed.cpp \
	../src/LocalGooseDialogueCompletionFeed.hpp \
	../src/LocalGooseDialoguePreferredSubmitter.cpp \
	../src/LocalGooseDialoguePreferredSubmitter.hpp \
	../src/LocalGooseDialogueResponder.cpp \
	../src/LocalGooseDialogueResponder.hpp \
	../src/LocalGooseDialogueResponderDispatcher.cpp \
	../src/LocalGooseDialogueResponderDispatcher.hpp \
	../src/LocalGooseDialogueResponderStore.cpp \
	../src/LocalGooseDialogueResponderStore.hpp \
	../src/LocalGooseDialogueThreadStore.cpp \
	../src/LocalGooseDialogueThreadStore.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_dialogue_responder_dispatcher_test_LDADD = \
	$(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

local_goose_dialogue_v2_handler_test_SOURCES = \
	local_goose_dialogue_v2_handler_test.cpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/LocalGooseDialogueV2Handler.cpp \
	../src/LocalGooseDialogueV2Handler.hpp \
	../src/LocalGooseRunner.cpp \
	../src/LocalGooseRunner.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
local_goose_dialogue_v2_handler_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)
local_goose_dialogue_v2_handler_test_LDFLAGS = -pthread

local_goose_dialogue_handler_test_SOURCES = \
	local_goose_dialogue_handler_test.cpp \
	../src/LocalGooseDialogue.cpp \
	../src/LocalGooseDialogue.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/LocalGooseDialogueHandler.cpp \
	../src/LocalGooseDialogueHandler.hpp \
	../src/LocalGooseRunner.cpp \
	../src/LocalGooseRunner.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
local_goose_dialogue_handler_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)
local_goose_dialogue_handler_test_LDFLAGS = -pthread

local_goose_cycle_stimulus_service_test_SOURCES = \
	local_goose_cycle_stimulus_service_test.cpp \
	../src/LocalContinuityObservation.cpp \
	../src/LocalContinuityObservation.hpp \
	../src/LocalGooseCognition.cpp \
	../src/LocalGooseCognition.hpp \
	../src/LocalGooseCycle.cpp \
	../src/LocalGooseCycle.hpp \
	../src/LocalGooseCycleStimulusControl.cpp \
	../src/LocalGooseCycleStimulusControl.hpp \
	../src/LocalGooseCycleStimulusService.cpp \
	../src/LocalGooseCycleStimulusService.hpp \
	../src/LocalGooseCycleStimulusStore.cpp \
	../src/LocalGooseCycleStimulusStore.hpp \
	../src/LocalGooseCycleStore.cpp \
	../src/LocalGooseCycleStore.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_cycle_stimulus_service_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

local_goose_cycle_stimulus_store_test_SOURCES = \
	local_goose_cycle_stimulus_store_test.cpp \
	../src/LocalGooseCycleStimulusStore.cpp \
	../src/LocalGooseCycleStimulusStore.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_cycle_stimulus_store_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

local_wait_handler_test_SOURCES = \
	local_wait_handler_test.cpp \
	../src/LocalWaitHandler.cpp \
	../src/LocalWaitHandler.hpp
local_wait_handler_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

openai_activation_test_SOURCES = \
	openai_activation_test.cpp \
	../src/CurlHttpTransport.cpp \
	../src/CurlHttpTransport.hpp \
	../src/FileSecretSource.cpp \
	../src/FileSecretSource.hpp \
	../src/HttpTransport.hpp \
	../src/OpenAIActivation.cpp \
	../src/OpenAIActivation.hpp \
	../src/OpenAIResponsesProvider.cpp \
	../src/OpenAIResponsesProvider.hpp \
	../src/Provider.hpp \
	../src/ProviderTaskHandler.cpp \
	../src/ProviderTaskHandler.hpp \
	../src/SecretSource.hpp \
	../src/TaskExecutor.hpp
openai_activation_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) $(CURL_LIBS)

openai_json_schema_transport_test_SOURCES = \
	openai_json_schema_transport_test.cpp \
	../src/HttpTransport.hpp \
	../src/OpenAIJsonSchemaTransport.cpp \
	../src/OpenAIJsonSchemaTransport.hpp \
	../src/OpenAIResponsesProvider.cpp \
	../src/OpenAIResponsesProvider.hpp \
	../src/Provider.hpp \
	../src/ResumeDecisionStructuredOutput.hpp \
	../src/SecretSource.hpp
openai_json_schema_transport_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

openai_one_shot_test_SOURCES = \
	openai_one_shot_test.cpp \
	../src/OpenAIOneShot.cpp \
	../src/OpenAIOneShot.hpp \
	../src/OpenAITask.cpp \
	../src/OpenAITask.hpp \
	../src/TaskDispatcher.cpp \
	../src/TaskDispatcher.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp \
	../src/TaskReport.cpp \
	../src/TaskReport.hpp \
	../src/WorkController.cpp \
	../src/WorkController.hpp
openai_one_shot_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

openai_responses_hardening_test_SOURCES = \
	openai_responses_hardening_test.cpp \
	../src/HttpTransport.hpp \
	../src/OpenAIResponsesProvider.cpp \
	../src/OpenAIResponsesProvider.hpp \
	../src/Provider.hpp \
	../src/SecretSource.hpp
openai_responses_hardening_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

openai_responses_provider_test_SOURCES = \
	openai_responses_provider_test.cpp \
	../src/HttpTransport.hpp \
	../src/OpenAIResponsesProvider.cpp \
	../src/OpenAIResponsesProvider.hpp \
	../src/Provider.hpp \
	../src/SecretSource.hpp
openai_responses_provider_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

provider_task_handler_test_SOURCES = \
	provider_task_handler_test.cpp \
	../src/Provider.hpp \
	../src/ProviderTaskHandler.cpp \
	../src/ProviderTaskHandler.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
provider_task_handler_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

provider_usage_durability_test_SOURCES = \
	provider_usage_durability_test.cpp \
	../src/Provider.hpp \
	../src/ProviderTaskHandler.cpp \
	../src/ProviderTaskHandler.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
provider_usage_durability_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

resume_after_wake_structured_normalization_test_SOURCES = \
	resume_after_wake_structured_normalization_test.cpp \
	../src/ResumeAfterWakeCognition.cpp \
	../src/ResumeAfterWakeCognition.hpp \
	../src/ResumeAfterWake.hpp \
	../src/TaskExecutor.hpp
resume_after_wake_structured_normalization_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

resume_after_wake_test_SOURCES = \
	resume_after_wake_test.cpp \
	../src/ExplicitWake.cpp \
	../src/ExplicitWake.hpp \
	../src/WakeSourceDecision.cpp \
	../src/WakeSourceDecision.hpp \
	../src/ResumeAfterWake.cpp \
	../src/ResumeAfterWake.hpp
resume_after_wake_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

state_lock_test_SOURCES = \
	state_lock_test.cpp \
	../src/StateLock.cpp \
	../src/StateLock.hpp
state_lock_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

task_executor_test_SOURCES = \
	task_executor_test.cpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
task_executor_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

task_dispatcher_test_SOURCES = \
	task_dispatcher_test.cpp \
	../src/TaskDispatcher.cpp \
	../src/TaskDispatcher.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
task_dispatcher_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

task_report_test_SOURCES = \
	task_report_test.cpp \
	../src/TaskReport.cpp \
	../src/TaskReport.hpp
task_report_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

wake_intent_adversarial_test_SOURCES = \
	wake_intent_adversarial_test.cpp \
	../src/BoundedReflection.cpp \
	../src/BoundedReflection.hpp \
	../src/ExplicitWake.cpp \
	../src/ExplicitWake.hpp \
	../src/WakeSourceDecision.cpp \
	../src/WakeSourceDecision.hpp \
	../src/LiveControl.cpp \
	../src/LiveControl.hpp \
	../src/LiveControlProcessor.cpp \
	../src/LiveControlProcessor.hpp \
	../src/LocalGooseDialoguePreferredSubmitter.cpp \
	../src/LocalGooseDialoguePreferredSubmitter.hpp \
	../src/LocalGooseDialogueResponder.cpp \
	../src/LocalGooseDialogueResponder.hpp \
	../src/LocalGooseDialogueResponderDispatcher.cpp \
	../src/LocalGooseDialogueResponderDispatcher.hpp \
	../src/LocalGooseDialogueResponderStore.cpp \
	../src/LocalGooseDialogueResponderStore.hpp \
	../src/LocalGooseDialogueCompletionFeed.cpp \
	../src/LocalGooseDialogueCompletionFeed.hpp \
	../src/LocalGooseDialogueThreadStore.cpp \
	../src/LocalGooseDialogueThreadStore.hpp \
	../src/LocalGooseDialogue.cpp \
	../src/LocalGooseDialogue.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/LocalEchoHandler.cpp \
	../src/LocalEchoHandler.hpp \
	../src/OpenAITask.cpp \
	../src/OpenAITask.hpp \
	../src/TaskDispatcher.cpp \
	../src/TaskDispatcher.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp \
	../src/TaskReport.cpp \
	../src/TaskReport.hpp \
	../src/WorkController.cpp \
	../src/WorkController.hpp
wake_intent_adversarial_test_LDADD = \
	$(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

wake_status_test_SOURCES = \
	wake_status_test.cpp \
	../src/BoundedReflection.cpp \
	../src/BoundedReflection.hpp \
	../src/ExplicitWake.cpp \
	../src/ExplicitWake.hpp \
	../src/WakeSourceDecision.cpp \
	../src/WakeSourceDecision.hpp \
	../src/LiveControl.cpp \
	../src/LiveControl.hpp \
	../src/LiveControlProcessor.cpp \
	../src/LiveControlProcessor.hpp \
	../src/LocalGooseDialoguePreferredSubmitter.cpp \
	../src/LocalGooseDialoguePreferredSubmitter.hpp \
	../src/LocalGooseDialogueResponder.cpp \
	../src/LocalGooseDialogueResponder.hpp \
	../src/LocalGooseDialogueResponderDispatcher.cpp \
	../src/LocalGooseDialogueResponderDispatcher.hpp \
	../src/LocalGooseDialogueResponderStore.cpp \
	../src/LocalGooseDialogueResponderStore.hpp \
	../src/LocalGooseDialogueCompletionFeed.cpp \
	../src/LocalGooseDialogueCompletionFeed.hpp \
	../src/LocalGooseDialogueThreadStore.cpp \
	../src/LocalGooseDialogueThreadStore.hpp \
	../src/LocalGooseDialogue.cpp \
	../src/LocalGooseDialogue.hpp \
	../src/LocalGooseDialogueV2.cpp \
	../src/LocalGooseDialogueV2.hpp \
	../src/LocalGooseDialogueV3.cpp \
	../src/LocalGooseDialogueV3.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp \
	../src/LocalEchoHandler.cpp \
	../src/LocalEchoHandler.hpp \
	../src/OpenAITask.cpp \
	../src/OpenAITask.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp \
	../src/TaskReport.cpp \
	../src/TaskReport.hpp
wake_status_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

work_controller_test_SOURCES = \
	work_controller_test.cpp \
	../src/WorkController.cpp \
	../src/WorkController.hpp \
	../src/TaskDispatcher.cpp \
	../src/TaskDispatcher.hpp \
	../src/TaskExecutor.cpp \
	../src/TaskExecutor.hpp
work_controller_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)

local_goose_settled_inspection_test_SOURCES = \
	local_goose_settled_inspection_test.cpp \
	../src/LocalGooseSettledInspection.cpp \
	../src/LocalGooseSettledInspection.hpp \
	../src/LocalContinuityObservation.cpp \
	../src/LocalContinuityObservation.hpp \
	../src/LocalGooseCognition.cpp \
	../src/LocalGooseCognition.hpp \
	../src/LocalGooseCycle.cpp \
	../src/LocalGooseCycle.hpp \
	../src/LocalGooseCycleStore.cpp \
	../src/LocalGooseCycleStore.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_settled_inspection_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

local_goose_cycle_memory_test_SOURCES = \
	local_goose_cycle_memory_test.cpp \
	../src/LocalGooseCycleMemory.cpp \
	../src/LocalGooseCycleMemory.hpp \
	../src/LocalGooseCycle.cpp \
	../src/LocalGooseCycle.hpp \
	../src/LocalGooseCognition.cpp \
	../src/LocalGooseCognition.hpp \
	../src/LocalContinuityObservation.cpp \
	../src/LocalContinuityObservation.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_cycle_memory_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)


local_goose_cycle_v2_test_SOURCES = \
	local_goose_cycle_v2_test.cpp \
	../src/LocalGooseCycleV2.cpp \
	../src/LocalGooseCycleV2.hpp \
	../src/LocalGooseCycleMemory.cpp \
	../src/LocalGooseCycleMemory.hpp \
	../src/LocalGooseCycle.cpp \
	../src/LocalGooseCycle.hpp \
	../src/LocalGooseCognition.cpp \
	../src/LocalGooseCognition.hpp \
	../src/LocalContinuityObservation.cpp \
	../src/LocalContinuityObservation.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_cycle_v2_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS)


local_goose_v2_bridge_proof_test_SOURCES = \
	local_goose_v2_bridge_proof_test.cpp \
	../src/LocalGooseV2BridgeProof.cpp \
	../src/LocalGooseV2BridgeProof.hpp \
	../src/LocalGooseCycleMemory.cpp \
	../src/LocalGooseCycleMemory.hpp \
	../src/LocalGooseCycle.cpp \
	../src/LocalGooseCycle.hpp \
	../src/LocalGooseCognition.cpp \
	../src/LocalGooseCognition.hpp \
	../src/LocalContinuityObservation.cpp \
	../src/LocalContinuityObservation.hpp \
	../src/LocalGooseCycleStore.cpp \
	../src/LocalGooseCycleStore.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_v2_bridge_proof_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3


local_goose_v2_cutover_model_test_SOURCES = \
	local_goose_v2_cutover_model_test.cpp \
	../src/LocalGooseV2CutoverModel.cpp \
	../src/LocalGooseV2CutoverTransition.cpp \
	../src/LocalGooseV2CutoverModel.hpp \
	../src/LocalGooseV2BridgeProof.cpp \
	../src/LocalGooseV2BridgeProof.hpp \
	../src/LocalGooseCycleV2.cpp \
	../src/LocalGooseCycleV2.hpp \
	../src/LocalGooseCycleMemory.cpp \
	../src/LocalGooseCycleMemory.hpp \
	../src/LocalGooseCycle.cpp \
	../src/LocalGooseCycle.hpp \
	../src/LocalGooseCognition.cpp \
	../src/LocalGooseCognition.hpp \
	../src/LocalContinuityObservation.cpp \
	../src/LocalContinuityObservation.hpp \
	../src/LocalGooseCycleStore.cpp \
	../src/LocalGooseCycleStore.hpp \
	../src/Sha256.cpp \
	../src/Sha256.hpp
local_goose_v2_cutover_model_test_LDADD = $(GAUDERE_LIBS) $(JSON_LIBS) -lsqlite3

# Pure source-only state transitions, independent of JSON/SQLite/provider.
local_goose_v2_cutover_transition_matrix_test_SOURCES = \
	local_goose_v2_cutover_transition_matrix_test.cpp \
	../src/LocalGooseV2CutoverTransition.cpp \
	../src/LocalGooseV2CutoverModel.hpp
