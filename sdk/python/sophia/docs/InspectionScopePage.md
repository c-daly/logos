# InspectionScopePage


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**scopes** | [**List[InspectionScope]**](InspectionScope.md) |  | [optional] [default to []]
**next_cursor** | **str** |  | [optional] 
**availability** | **str** |  | [optional] [default to 'available']
**reason** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.inspection_scope_page import InspectionScopePage

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionScopePage from a JSON string
inspection_scope_page_instance = InspectionScopePage.from_json(json)
# print the JSON string representation of the object
print(InspectionScopePage.to_json())

# convert the object into a dict
inspection_scope_page_dict = inspection_scope_page_instance.to_dict()
# create an instance of InspectionScopePage from a dict
inspection_scope_page_from_dict = InspectionScopePage.from_dict(inspection_scope_page_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


