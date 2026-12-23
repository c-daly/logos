# InspectionReadback

Separate decoded retained evidence from recorded journal material.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**record_id** | **str** |  | 
**correlation** | [**CognitiveCorrelation**](CognitiveCorrelation.md) |  | 
**availability** | **str** |  | 
**reason** | **str** |  | [optional] 
**source** | **str** |  | 
**receipt** | [**ReceiptDetail**](ReceiptDetail.md) |  | [optional] 
**content** | **object** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.inspection_readback import InspectionReadback

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionReadback from a JSON string
inspection_readback_instance = InspectionReadback.from_json(json)
# print the JSON string representation of the object
print(InspectionReadback.to_json())

# convert the object into a dict
inspection_readback_dict = inspection_readback_instance.to_dict()
# create an instance of InspectionReadback from a dict
inspection_readback_from_dict = InspectionReadback.from_dict(inspection_readback_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


