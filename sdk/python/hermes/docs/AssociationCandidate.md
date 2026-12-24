# AssociationCandidate

One actual decoded occurrence returned by the associative recall pass.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**event_id** | **str** |  | 
**proposal_event_id** | **str** |  | [optional] 
**sequence** | **int** |  | 
**whole_digest** | **str** |  | 
**material_members_digest** | **str** |  | [optional] 
**cue_members_digest** | **str** |  | [optional] 
**conversation_id** | **str** |  | [optional] 
**request_id** | **str** |  | [optional] 
**source** | **str** |  | [optional] 
**role** | **str** |  | [optional] 
**disposition** | **str** |  | 
**reason** | **str** |  | [optional] 
**extras** | [**List[BindingReference]**](BindingReference.md) |  | [optional] [default to []]
**extras_truncated** | **bool** |  | [optional] [default to False]
**score** | **float** |  | [optional] 

## Example

```python
from logos_hermes_sdk.models.association_candidate import AssociationCandidate

# TODO update the JSON string below
json = "{}"
# create an instance of AssociationCandidate from a JSON string
association_candidate_instance = AssociationCandidate.from_json(json)
# print the JSON string representation of the object
print(AssociationCandidate.to_json())

# convert the object into a dict
association_candidate_dict = association_candidate_instance.to_dict()
# create an instance of AssociationCandidate from a dict
association_candidate_from_dict = AssociationCandidate.from_dict(association_candidate_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


