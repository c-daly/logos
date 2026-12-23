# InspectionRecord

One producer-owned observed stage and its actual source references.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**record_id** | **str** |  | 
**producer** | **str** |  | 
**correlation** | [**CognitiveCorrelation**](CognitiveCorrelation.md) |  | 
**availability** | **str** |  | [optional] [default to 'available']
**outcome** | **str** |  | 
**reason** | **str** |  | [optional] 
**references** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]
**detail** | [**Detail**](Detail.md) |  | 

## Example

```python
from logos_hermes_sdk.models.inspection_record import InspectionRecord

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionRecord from a JSON string
inspection_record_instance = InspectionRecord.from_json(json)
# print the JSON string representation of the object
print(InspectionRecord.to_json())

# convert the object into a dict
inspection_record_dict = inspection_record_instance.to_dict()
# create an instance of InspectionRecord from a dict
inspection_record_from_dict = InspectionRecord.from_dict(inspection_record_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


