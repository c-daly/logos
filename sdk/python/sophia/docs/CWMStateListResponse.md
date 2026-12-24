# CWMStateListResponse


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**states** | [**List[CWMStateResponse]**](CWMStateResponse.md) |  | 
**model_type** | **str** | Applied type filter, if any | [optional] 
**total** | **int** | Number of states returned | 

## Example

```python
from logos_sophia_sdk.models.cwm_state_list_response import CWMStateListResponse

# TODO update the JSON string below
json = "{}"
# create an instance of CWMStateListResponse from a JSON string
cwm_state_list_response_instance = CWMStateListResponse.from_json(json)
# print the JSON string representation of the object
print(CWMStateListResponse.to_json())

# convert the object into a dict
cwm_state_list_response_dict = cwm_state_list_response_instance.to_dict()
# create an instance of CWMStateListResponse from a dict
cwm_state_list_response_from_dict = CWMStateListResponse.from_dict(cwm_state_list_response_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


