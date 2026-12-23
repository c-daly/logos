# EvidenceReference

Opaque identity, qualified by source and relationship where known.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | 
**id** | **str** |  | 
**life_id** | **str** |  | [optional] 
**digest** | **str** |  | [optional] 
**label** | **str** |  | [optional] 
**relation** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.evidence_reference import EvidenceReference

# TODO update the JSON string below
json = "{}"
# create an instance of EvidenceReference from a JSON string
evidence_reference_instance = EvidenceReference.from_json(json)
# print the JSON string representation of the object
print(EvidenceReference.to_json())

# convert the object into a dict
evidence_reference_dict = evidence_reference_instance.to_dict()
# create an instance of EvidenceReference from a dict
evidence_reference_from_dict = EvidenceReference.from_dict(evidence_reference_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


