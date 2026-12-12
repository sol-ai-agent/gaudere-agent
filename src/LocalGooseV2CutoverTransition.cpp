// Pure, source-only cutover state transitions.
// This translation unit deliberately has NO nlohmann, database or I/O
// dependency. It does NOT prove that a durable V1 fence was committed.
#include "LocalGooseV2CutoverModel.hpp"

#include <limits>
#include <string>
#include <string_view>

namespace gaudere_agent {
namespace {
using Phase = LocalGooseV2CutoverPhase;
using Event = LocalGooseV2CutoverEvent;
using Result = LocalGooseV2CutoverResult;
using Record = LocalGooseV2CutoverRecord;
using Step = LocalGooseV2CutoverStep;

bool digest(const std::string_view s) noexcept
{
    if (s.size() != 64) return false;
    for (const char c : s)
        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')))
            return false;
    return true;
}

bool identity(const std::string_view value, const std::string_view prefix) noexcept
{
    return value.size() == prefix.size() + 64
        && value.substr(0, prefix.size()) == prefix
        && digest(value.substr(prefix.size()));
}

bool same_receipt(const Record& record,
                  const std::string_view id,
                  const std::string_view input_sha) noexcept
{
    return id == record.v2_task_id && input_sha == record.v2_input_sha256;
}

bool duplicate(const Record& current, const Event event,
               const std::uint64_t expected_revision,
               const std::uint64_t epoch,
               const std::string_view receipt_id,
               const std::string_view receipt_sha) noexcept
{
    if (current.revision == 0 || expected_revision != current.revision - 1)
        return false;
    switch (event) {
    case Event::fence_v1:
        return current.phase == Phase::fenced && epoch == current.fence_epoch;
    case Event::freeze_identity:
        return current.phase == Phase::frozen && epoch == current.fence_epoch;
    case Event::confirm_publish:
        return current.phase == Phase::published && epoch == current.fence_epoch
            && same_receipt(current, receipt_id, receipt_sha);
    case Event::abort_pre_freeze:
        return current.phase == Phase::aborted && epoch == current.fence_epoch;
    case Event::quarantine:
        return current.phase == Phase::quarantined && epoch == current.fence_epoch;
    }
    return false;
}

Step fail(const Result result) { return {result, std::nullopt}; }

} // namespace

bool valid_local_goose_v2_cutover_record(const Record& r) noexcept
{
    if (!identity(r.candidate_id, local_goose_v2_cutover_candidate_prefix)
        || !identity(r.v2_task_id, local_goose_cycle_v2_task_prefix)
        || !digest(r.v2_input_sha256)
        || r.fence_epoch >
           static_cast<std::uint64_t>(std::numeric_limits<std::int64_t>::max()))
        return false;

    switch (r.phase) {
    case Phase::proposal:
        return r.revision == 0 && r.fence_epoch == 0;
    case Phase::fenced:
        return r.revision == 1 && r.fence_epoch != 0;
    case Phase::frozen:
        return r.revision == 2 && r.fence_epoch != 0;
    case Phase::published:
        return r.revision == 3 && r.fence_epoch != 0;
    case Phase::aborted:
        return (r.revision == 1 && r.fence_epoch == 0)
            || (r.revision == 2 && r.fence_epoch != 0);
    case Phase::quarantined:
        return r.fence_epoch != 0
            && (r.revision == 2 || r.revision == 3 || r.revision == 4);
    }
    return false;
}

LocalGooseV2CutoverStep simulate_local_goose_v2_cutover(
    const Record& current, const Event event,
    const std::uint64_t expected_revision, const std::uint64_t epoch,
    const std::string_view receipt_id,
    const std::string_view receipt_sha) noexcept
{
    if (!valid_local_goose_v2_cutover_record(current))
        return fail(Result::invalid);
    if (event != Event::confirm_publish
        && (!receipt_id.empty() || !receipt_sha.empty()))
        return fail(Result::invalid);
    if (current.revision != expected_revision) {
        if (duplicate(current, event, expected_revision, epoch,
                      receipt_id, receipt_sha))
            return {Result::duplicate, current};
        return fail(Result::conflict);
    }
    // A terminal ledger cannot be restarted, regardless of a forged or
    // stale owner epoch. Preserve only exact previous-transition replay
    // handled above as a duplicate.
    if (current.phase == Phase::aborted
        || current.phase == Phase::quarantined)
        return fail(Result::invalid);
    if (current.phase != Phase::proposal
        && epoch != current.fence_epoch)
        return fail(Result::conflict);

    Record next = current;
    switch (current.phase) {
    case Phase::proposal:
        if (event == Event::fence_v1
            && epoch > 0
            && epoch <= static_cast<std::uint64_t>(
                std::numeric_limits<std::int64_t>::max())) {
            next.phase = Phase::fenced;
            next.fence_epoch = epoch;
        } else if (event == Event::abort_pre_freeze && epoch == 0) {
            next.phase = Phase::aborted;
        } else {
            return fail(Result::invalid);
        }
        break;
    case Phase::fenced:
        if (event == Event::freeze_identity)
            next.phase = Phase::frozen;
        else if (event == Event::abort_pre_freeze)
            next.phase = Phase::aborted;
        else if (event == Event::quarantine)
            next.phase = Phase::quarantined;
        else
            return fail(Result::invalid);
        break;
    case Phase::frozen:
        if (event == Event::confirm_publish
            && same_receipt(current, receipt_id, receipt_sha))
            next.phase = Phase::published;
        else if (event == Event::quarantine)
            next.phase = Phase::quarantined;
        else
            return fail(Result::invalid);
        break;
    case Phase::published:
        if (event == Event::quarantine)
            next.phase = Phase::quarantined;
        else
            return fail(Result::invalid);
        break;
    case Phase::aborted:
    case Phase::quarantined:
        return fail(Result::invalid);
    }
    ++next.revision;
    if (!valid_local_goose_v2_cutover_record(next))
        return fail(Result::invalid);
    return {Result::accepted, next};
}
} // namespace gaudere_agent
