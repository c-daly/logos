import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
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
                evidence_truncated: false, candidates_truncated: false,
                candidates_omitted_count: 0, recall_minimum: 0.99,
                score_availability: 'unavailable',
                candidates: [{ event_id: 'earlier', sequence: 2,
                    whole_digest: 'support', disposition: 'selected',
                    extras_truncated: false, extras: [] }],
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
        const common = {
            life_id: 'life', conversation_id: 'conversation café', request_id: 'turn',
            occurred_at: stamp,
        };
        const conversationPage = {
            version: 1, life_id: 'life', conversation_id: 'conversation café',
            through_sequence: 12, next_sequence: 9, has_more: true,
            messages: [
                {...common, event_id: 'observation', sequence: 2, role: 'user', kind: 'foreground', text: 'Original words.'},
                {...common, event_id: 'followup-output:action', sequence: 8, role: 'assistant', kind: 'followup', text: 'Afterthought: café.', action_id: 'action', decision_id: 'decision', decision_digest: 'a'.repeat(64)},
            ],
        };
        const { ConversationApi } = require(path.resolve(root, service, 'apis/index.js'));
        const { Configuration } = require(path.resolve(root, service, 'runtime.js'));
        const api = new ConversationApi(new Configuration({
            basePath: 'https://sophia.example',
            accessToken: 'test-token',
            fetchApi: async (url, init) => {
                const target = new URL(url);
                assert.equal(target.pathname, '/conversations/messages');
                assert.equal(target.searchParams.get('conversation_id'), 'conversation café');
                assert.equal(target.searchParams.get('life_id'), 'life');
                assert.equal(target.searchParams.get('after_sequence'), '1');
                assert.equal(target.searchParams.get('limit'), '20');
                assert.equal(new Headers(init.headers).get('authorization'), 'Bearer test-token');
                return new Response(JSON.stringify(conversationPage), {status: 200});
            },
        }));
        const resumed = await api.listConversationMessages({conversationId: 'conversation café', lifeId: 'life', afterSequence: 1, limit: 20});
        assert.equal(resumed.messages[1].actionId, 'action');
        assert.equal(resumed.messages[1].text, 'Afterthought: café.');
        assert.equal(resumed.nextSequence, 9);
        assert.deepEqual(normalize(sdk.ConversationMessagePageToJSON(resumed)), conversationPage);

        const readback = {
            schema_version: 1, record_id: 'record', correlation: { life_id: 'life' },
            availability: 'available', source: 'verified_retained',
            receipt: { kind: 'receipt', status: 'committed', whole_digest: 'digest' },
            content: { arbitrary_content_key: ['preserved', 0] },
        };
        assert.deepEqual(normalize(sdk.InspectionReadbackToJSON(sdk.InspectionReadbackFromJSON(readback))), readback);

        const browse = {
            schema_version: 1, availability: 'available', high_watermark: 7,
            items: [{ kind: 'conversation', id: 'conversation', life_id: 'life',
                summary: { through_sequence: 7, occurrence_count: 4, completed_count: 4,
                    first_sequence: 1, last_sequence: 7, first_occurred_at: stamp,
                    last_occurred_at: stamp, conversation_count: 1, request_count: 2,
                    indexed_count: 4, role_counts: { user: 2 }, experience_kind_counts: { text: 4 },
                    source_counts: { hermes: 2 }, counts_truncated: false, association_query_count: 2,
                    association_status_counts: { accepted: 1, miss: 1 }, graph_annotation_count: 1,
                    graph_result_count: 1, graph_stored_node_count: 3, graph_stored_edge_count: 2 } }],
        };
        assert.deepEqual(normalize(sdk.InspectionBrowsePageToJSON(sdk.InspectionBrowsePageFromJSON(browse))), browse);

        const vector = {
            schema_version: 1, record_id: 'record', correlation: { life_id: 'life' },
            availability: 'available', source: 'verified_retained', outer_whole_digest: 'outer',
            material_whole_digest: 'material', material_member_count: 2, cue_member_count: 1,
            vector: { kind: 'outer_whole', index: 0, width: 2, dtype: 'complex64', digest: 'outer',
                real: [0, 0.25], imaginary: [-1, 0.125] },
        };
        assert.deepEqual(normalize(sdk.InspectionVectorReadbackToJSON(sdk.InspectionVectorReadbackFromJSON(vector))), vector);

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
    } else {
        // The inner canonical material is opaque to the SDK. Numeric spelling,
        // sub-millisecond timestamps and Unicode must survive serialization.
        const decision_json = '{"act":{"claims":[{"attribution":"earlier measurement","certainty":"possible","claim_id":"claim","object":{"kind":"literal","unit":"kg","value":7.0},"polarity":"negative","predicate":{"kind":"entity","label":"has mass","ref":"relation-1"},"scope":"record","subject":{"kind":"entity","label":"A","ref":"node-1"},"support_refs":["e1","e2"],"valid_from":"2026-12-22T04:05:06.123456Z","valid_until":"2026-12-23T04:05:06.123456Z"}],"kind":"inform"},' +
            '"based_on_sequence":5,"conversation_id":"café","decided_at":"2026-12-23T04:05:07.123456Z","decision_id":"7fad68bd-d80e-5e36-a4a1-e46264041871",' +
            '"evidence":[{"event_id":"previous","kind":"occurrence","life_id":"life","material_members_digest":"' + 'b'.repeat(64) + '","ref":"e1","sequence":3,"whole_digest":"' + 'a'.repeat(64) + '"},{"kind":"graph","record_id":"edge-1","record_kind":"edge","ref":"e2","snapshot_digest":"' + 'c'.repeat(64) + '","source_event_id":null}],' +
            '"life_id":"life","request_id":"request","supersedes":null,"user_event_id":"a0cf0111-0a69-5202-aadd-8a4a4dc3c0a6","user_generation":"00001797998706123456:887f8b278bd13e37d898e8a783819df06f37e1f5e61883b26e5fb774b1690962:00","version":1}';
        const realizationRequest = {version: 1, decision_json};
        const decoded = sdk.LanguageRealizationRequestFromJSON(realizationRequest);
        assert.deepEqual(normalize(sdk.LanguageRealizationRequestToJSON(decoded)), realizationRequest);
        const result = {
            version: 1, decision_id: '7fad68bd-d80e-5e36-a4a1-e46264041871',
            decision_digest: createHash('sha256').update(decision_json).digest('hex'),
            renderer_version: 'deterministic-v1', text: 'The selected café words.',
        };
        const { LanguageRealizationApi } = require(path.resolve(root, service, 'apis/index.js'));
        const { Configuration } = require(path.resolve(root, service, 'runtime.js'));
        const api = new LanguageRealizationApi(new Configuration({
            basePath: 'https://hermes.example',
            accessToken: 'test-token',
            fetchApi: async (url, init) => {
                assert.equal(url, 'https://hermes.example/language/realize');
                assert.deepEqual(JSON.parse(init.body), realizationRequest);
                assert.equal(new Headers(init.headers).get('authorization'), 'Bearer test-token');
                return new Response(JSON.stringify(result), {status: 200});
            },
        }));
        const response = await api.realizeLanguageDecision({languageRealizationRequest: decoded});
        assert.deepEqual(normalize(sdk.LanguageRealizationToJSON(response)), result);
    }
}
console.log('Sophia and Hermes inspection and language realization SDK wire round trips passed');
