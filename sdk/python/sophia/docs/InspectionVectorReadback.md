# InspectionVectorReadback

Verified occurrence composition and one selected vector, with bounded wire output.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**record_id** | **str** |  | 
**correlation** | [**CognitiveCorrelation**](CognitiveCorrelation.md) |  | 
**availability** | **str** |  | 
**reason** | **str** |  | [optional] 
**source** | **str** |  | 
**codec_version** | **str** |  | [optional] 
**outer_whole_digest** | **str** |  | [optional] 
**material_whole_digest** | **str** |  | [optional] 
**material_member_count** | **int** |  | [optional] 
**cue_member_count** | **int** |  | [optional] 
**vector** | [**InspectionVector**](InspectionVector.md) |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.inspection_vector_readback import InspectionVectorReadback

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionVectorReadback from a JSON string
inspection_vector_readback_instance = InspectionVectorReadback.from_json(json)
# print the JSON string representation of the object
print(InspectionVectorReadback.to_json())

# convert the object into a dict
inspection_vector_readback_dict = inspection_vector_readback_instance.to_dict()
# create an instance of InspectionVectorReadback from a dict
inspection_vector_readback_from_dict = InspectionVectorReadback.from_dict(inspection_vector_readback_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


