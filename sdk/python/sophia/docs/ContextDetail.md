# ContextDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'context']
**disposition** | **str** |  | 
**generation** | **str** |  | [optional] 
**status** | **str** |  | [optional] 
**hcg_references** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]
**association_references** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]
**provider_request_id** | **str** |  | [optional] 
**response_id** | **str** |  | [optional] 
**prepared_input** | **object** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.context_detail import ContextDetail

# TODO update the JSON string below
json = "{}"
# create an instance of ContextDetail from a JSON string
context_detail_instance = ContextDetail.from_json(json)
# print the JSON string representation of the object
print(ContextDetail.to_json())

# convert the object into a dict
context_detail_dict = context_detail_instance.to_dict()
# create an instance of ContextDetail from a dict
context_detail_from_dict = ContextDetail.from_dict(context_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


