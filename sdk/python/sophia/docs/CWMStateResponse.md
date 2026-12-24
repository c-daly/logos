# CWMStateResponse


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**state_id** | **str** |  | 
**model_type** | **str** |  | 
**source** | **str** |  | 
**timestamp** | **str** | Timestamp string. A persisted record without a timestamp uses an empty string. | 
**confidence** | **float** |  | 
**status** | **str** | Observation, imagination, or reflection derivation | 
**links** | **Dict[str, object]** |  | [optional] 
**tags** | **List[str]** |  | [optional] [default to []]
**data** | **Dict[str, object]** |  | 

## Example

```python
from logos_sophia_sdk.models.cwm_state_response import CWMStateResponse

# TODO update the JSON string below
json = "{}"
# create an instance of CWMStateResponse from a JSON string
cwm_state_response_instance = CWMStateResponse.from_json(json)
# print the JSON string representation of the object
print(CWMStateResponse.to_json())

# convert the object into a dict
cwm_state_response_dict = cwm_state_response_instance.to_dict()
# create an instance of CWMStateResponse from a dict
cwm_state_response_from_dict = CWMStateResponse.from_dict(cwm_state_response_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


