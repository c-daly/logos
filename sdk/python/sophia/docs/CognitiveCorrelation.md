# CognitiveCorrelation

Separate causal identities, admission ordering and wall-clock time.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**life_id** | **str** |  | [optional] 
**conversation_id** | **str** |  | [optional] 
**request_id** | **str** |  | [optional] 
**event_id** | **str** |  | [optional] 
**attempt** | **int** |  | [optional] 
**sequence** | **int** |  | [optional] 
**occurred_at** | **datetime** |  | [optional] 
**produced_at** | **datetime** |  | [optional] 
**observed_at** | **datetime** |  | [optional] 
**related_event_ids** | **List[str]** |  | [optional] [default to []]
**trace_id** | **str** |  | [optional] 
**span_id** | **str** |  | [optional] 
**run_id** | **str** |  | [optional] 
**case_id** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.cognitive_correlation import CognitiveCorrelation

# TODO update the JSON string below
json = "{}"
# create an instance of CognitiveCorrelation from a JSON string
cognitive_correlation_instance = CognitiveCorrelation.from_json(json)
# print the JSON string representation of the object
print(CognitiveCorrelation.to_json())

# convert the object into a dict
cognitive_correlation_dict = cognitive_correlation_instance.to_dict()
# create an instance of CognitiveCorrelation from a dict
cognitive_correlation_from_dict = CognitiveCorrelation.from_dict(cognitive_correlation_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


