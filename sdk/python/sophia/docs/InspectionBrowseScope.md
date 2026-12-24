# InspectionBrowseScope

One browsable life, conversation or request and its owned evidence summary.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | 
**id** | **str** |  | 
**life_id** | **str** |  | [optional] 
**conversation_id** | **str** |  | [optional] 
**summary** | [**InspectionScopeSummary**](InspectionScopeSummary.md) |  | 

## Example

```python
from logos_sophia_sdk.models.inspection_browse_scope import InspectionBrowseScope

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionBrowseScope from a JSON string
inspection_browse_scope_instance = InspectionBrowseScope.from_json(json)
# print the JSON string representation of the object
print(InspectionBrowseScope.to_json())

# convert the object into a dict
inspection_browse_scope_dict = inspection_browse_scope_instance.to_dict()
# create an instance of InspectionBrowseScope from a dict
inspection_browse_scope_from_dict = InspectionBrowseScope.from_dict(inspection_browse_scope_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


