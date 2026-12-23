# InspectionPage


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**records** | [**List[InspectionRecord]**](InspectionRecord.md) |  | [optional] [default to []]
**next_cursor** | **str** |  | [optional] 
**high_watermark** | **int** |  | [optional] 
**availability** | **str** |  | [optional] [default to 'available']
**reason** | **str** |  | [optional] 

## Example

```python
from logos_hermes_sdk.models.inspection_page import InspectionPage

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionPage from a JSON string
inspection_page_instance = InspectionPage.from_json(json)
# print the JSON string representation of the object
print(InspectionPage.to_json())

# convert the object into a dict
inspection_page_dict = inspection_page_instance.to_dict()
# create an instance of InspectionPage from a dict
inspection_page_from_dict = InspectionPage.from_dict(inspection_page_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


