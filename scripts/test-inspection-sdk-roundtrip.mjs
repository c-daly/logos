import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import path from 'node:path';

const require = createRequire(import.meta.url);
const root = process.argv[2];
const stamp = '2026-12-23T12:34:56.789Z';
const generation = '00000000000000000001:' + 'a'.repeat(64) + ':01';
const normalize = value => JSON.parse(JSON.stringify(value));
const record = detail => ({
    schema_version: 1,
    record_id: 'record',
    producer: 'sophia',
    correlation: {
        life_id: 'life',
        conversation_id: 'conversation',
        request_id: 'turn',
        occurred_at: stamp,
        observed_at: stamp,
        sequence: 7,
        related_event_ids: ['source'],
    },
    outcome: 'observed',
    availability: 'available',
    references: [{ kind: 'event', id: 'source', life_id: 'life' }],
    detail,
});

for (const service of ['sophia', 'hermes']) {
    const sdk = require(path.resolve(root, service, 'models/index.js'));
    const page = {
        schema_version: 1,
        records: [
            record({ kind: 'receipt', status: 'committed', whole_digest: 'digest' }),
            record({
                kind: 'association', status: 'accepted', duration_ms: 0.2,
                earlier_count: 1, matched_count: 1, supporting_count: 1,
                evidence: [{ event_id: 'earlier', sequence: 2, whole_digest: 'support' }],
                evidence_truncated: false,
            }),
            record({ kind: 'context', disposition: 'consumed', generation,
                prepared_input: { source_payload_key: ['preserved', 0] } }),
            record({ kind: 'delivery', status: 'acknowledged', context_generation: generation }),
        ],
        next_cursor: 'cursor',
        availability: 'available',
        high_watermark: 8,
    };
    const decodedPage = sdk.InspectionPageFromJSON(page);
    assert.equal(decodedPage.records[0].correlation.lifeId, 'life');
    assert.equal(decodedPage.records[0].correlation.occurredAt.toISOString(), stamp);
    assert.deepEqual(normalize(sdk.InspectionPageToJSON(decodedPage)), page);

    if (service === 'sophia') {
        const readback = {
            schema_version: 1, record_id: 'record', correlation: { life_id: 'life' },
            availability: 'available', source: 'verified_retained',
            receipt: { kind: 'receipt', status: 'committed', whole_digest: 'digest' },
            content: { arbitrary_content_key: ['preserved', 0] },
        };
        assert.deepEqual(normalize(sdk.InspectionReadbackToJSON(sdk.InspectionReadbackFromJSON(readback))), readback);

        const run = {
            schema_version: 1,
            manifest: {
                schema_version: 1, run_id: 'reference', corpus_version: 'v1',
                protocol_version: 'v1', profile: 'ordinary', started_at: stamp,
                completed_at: stamp, revisions: { sophia: 'sha' }, artifacts: [],
                settings: { original_setting_key: 'keep' },
            },
            cases: [{
                case_id: 'case', family_id: 'family', capability_id: 'recall',
                intervention: 'no-cue', outcome: 'failed',
                observed: { original_content_key: 'wrong' },
                measurements: [{ name: 'latency', unit: 'ms', value: 0 }],
                evidence: [{ kind: 'event', id: 'source' }],
            }],
        };
        assert.deepEqual(normalize(sdk.BaselineRunToJSON(sdk.BaselineRunFromJSON(run))), run);
    }
}
console.log('Sophia and Hermes inspection SDK wire round trips passed');
