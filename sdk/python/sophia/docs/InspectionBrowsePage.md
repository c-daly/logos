# InspectionBrowsePage


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**items** | [**List[InspectionBrowseScope]**](InspectionBrowseScope.md) |  | [optional] [default to []]
**next_cursor** | **str** |  | [optional] 
**high_watermark** | **int** |  | [optional] 
**availability** | **str** |  | [optional] [default to 'available']
**reason** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.inspection_browse_page import InspectionBrowsePage

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionBrowsePage from a JSON string
inspection_browse_page_instance = InspectionBrowsePage.from_json(json)
# print the JSON string representation of the object
print(InspectionBrowsePage.to_json())

# convert the object into a dict
inspection_browse_page_dict = inspection_browse_page_instance.to_dict()
# create an instance of InspectionBrowsePage from a dict
inspection_browse_page_from_dict = InspectionBrowsePage.from_dict(inspection_browse_page_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


