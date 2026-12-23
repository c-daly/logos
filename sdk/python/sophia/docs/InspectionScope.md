# InspectionScope


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | 
**id** | **str** |  | 
**label** | **str** |  | [optional] 
**life_id** | **str** |  | [optional] 
**conversation_id** | **str** |  | [optional] 
**high_watermark** | **int** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.inspection_scope import InspectionScope

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionScope from a JSON string
inspection_scope_instance = InspectionScope.from_json(json)
# print the JSON string representation of the object
print(InspectionScope.to_json())

# convert the object into a dict
inspection_scope_dict = inspection_scope_instance.to_dict()
# create an instance of InspectionScope from a dict
inspection_scope_from_dict = InspectionScope.from_dict(inspection_scope_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


