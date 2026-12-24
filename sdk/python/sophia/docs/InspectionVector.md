# InspectionVector

A single actual vector selected from a verified retained occurrence.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | 
**index** | **int** |  | 
**width** | **int** |  | 
**dtype** | **str** |  | 
**digest** | **str** |  | 
**real** | **List[float]** |  | 
**imaginary** | **List[float]** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.inspection_vector import InspectionVector

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionVector from a JSON string
inspection_vector_instance = InspectionVector.from_json(json)
# print the JSON string representation of the object
print(InspectionVector.to_json())

# convert the object into a dict
inspection_vector_dict = inspection_vector_instance.to_dict()
# create an instance of InspectionVector from a dict
inspection_vector_from_dict = InspectionVector.from_dict(inspection_vector_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


