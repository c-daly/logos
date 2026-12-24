# Detail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'body']
**experience_kind** | **str** |  | [optional] 
**source** | **str** |  | [optional] 
**role** | **str** |  | [optional] 
**codec_version** | **str** |  | [optional] 
**whole_digest** | **str** |  | [optional] 
**material_digest** | **str** |  | [optional] 
**material_members_digest** | **str** |  | [optional] 
**cue_members_digest** | **str** |  | [optional] 
**time_digest** | **str** |  | [optional] 
**status** | **str** |  | 
**operation** | **str** |  | 
**node_ids** | **List[str]** |  | [optional] [default to []]
**edge_ids** | **List[str]** |  | [optional] [default to []]
**resolved_mentions** | [**List[GraphMention]**](GraphMention.md) |  | [optional] [default to []]
**candidate_count** | **int** |  | [optional] 
**selected** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**distance** | **float** |  | [optional] 
**distance_measure** | **str** |  | [optional] 
**cutoff** | **float** |  | [optional] 
**binding** | [**BindingReference**](BindingReference.md) |  | [optional] 
**bindings** | [**List[BindingReference]**](BindingReference.md) |  | [optional] [default to []]
**bindings_complete** | **bool** |  | [optional] 
**cues** | [**List[BindingReference]**](BindingReference.md) |  | [optional] [default to []]
**associated** | [**BindingReference**](BindingReference.md) |  | [optional] 
**evidence** | [**List[AssociationSupport]**](AssociationSupport.md) |  | [optional] [default to []]
**matched_count** | **int** |  | [optional] 
**supporting_count** | **int** |  | [optional] 
**earlier_count** | **int** |  | [optional] 
**same_conversation_count** | **int** |  | [optional] 
**distinct_request_count** | **int** |  | [optional] 
**eligible_count** | **int** |  | [optional] 
**distinct_extra_count** | **int** |  | [optional] 
**contribution** | [**AssociationContribution**](AssociationContribution.md) |  | [optional] 
**reason** | **str** |  | [optional] 
**before_sequence** | **int** |  | [optional] 
**qualification_rule** | **str** |  | [optional] 
**evidence_truncated** | **bool** |  | [optional] [default to False]
**duration_ms** | **float** |  | [optional] 
**candidates** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]
**candidates_truncated** | **bool** |  | [optional] [default to False]
**candidates_omitted_count** | **int** |  | [optional] 
**recall_minimum** | **float** |  | [optional] 
**score_availability** | **str** |  | [optional] 
**disposition** | **str** |  | 
**generation** | **str** |  | [optional] 
**hcg_references** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]
**association_references** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]
**provider_request_id** | **str** |  | [optional] 
**response_id** | **str** |  | [optional] 
**prepared_input** | **object** |  | [optional] 
**queue_event_id** | **str** |  | [optional] 
**payload_kind** | **str** |  | [optional] 
**context_generation** | **str** |  | [optional] 
**job_type** | **str** |  | 
**job_id** | **str** |  | [optional] 
**sequence** | **int** |  | [optional] 
**size_bytes** | **int** |  | [optional] 
**replayed_count** | **int** |  | [optional] 
**recovered** | **bool** |  | [optional] 
**goal** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**intent** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**observation** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**measured_effect** | **float** |  | [optional] 
**effect_unit** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.detail import Detail

# TODO update the JSON string below
json = "{}"
# create an instance of Detail from a JSON string
detail_instance = Detail.from_json(json)
# print the JSON string representation of the object
print(Detail.to_json())

# convert the object into a dict
detail_dict = detail_instance.to_dict()
# create an instance of Detail from a dict
detail_from_dict = Detail.from_dict(detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


