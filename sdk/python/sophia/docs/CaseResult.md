# CaseResult

Observed outcome for one case and intervention in an independent family.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**case_id** | **str** |  | 
**family_id** | **str** |  | 
**capability_id** | **str** |  | 
**intervention** | **str** |  | 
**outcome** | **str** |  | 
**expected** | **object** |  | [optional] 
**observed** | **object** |  | [optional] 
**reason** | **str** |  | [optional] 
**measurements** | [**List[Measurement]**](Measurement.md) |  | [optional] [default to []]
**evidence** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]

## Example

```python
from logos_sophia_sdk.models.case_result import CaseResult

# TODO update the JSON string below
json = "{}"
# create an instance of CaseResult from a JSON string
case_result_instance = CaseResult.from_json(json)
# print the JSON string representation of the object
print(CaseResult.to_json())

# convert the object into a dict
case_result_dict = case_result_instance.to_dict()
# create an instance of CaseResult from a dict
case_result_from_dict = CaseResult.from_dict(case_result_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


