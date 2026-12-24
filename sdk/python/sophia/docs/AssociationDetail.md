# AssociationDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'association']
**status** | **str** |  | 
**cues** | [**List[BindingReference]**](BindingReference.md) |  | [optional] [default to []]
**associated** | [**BindingReference**](BindingReference.md) |  | [optional] 
**evidence** | [**List[AssociationSupport]**](AssociationSupport.md) |  | [optional] [default to []]
**matched_count** | **int** |  | [optional] 
**supporting_count** | **int** |  | [optional] 
**earlier_count** | **int** |  | [optional] 
**same_conversation_count** | **int** |  | [optional] 
**distinct_request_count** | **int** |  | [optional] 
**eligible_count** | **int** |  | [optional] 
**candidate_count** | **int** |  | [optional] 
**distinct_extra_count** | **int** |  | [optional] 
**contribution** | [**AssociationContribution**](AssociationContribution.md) |  | [optional] 
**reason** | **str** |  | [optional] 
**before_sequence** | **int** |  | [optional] 
**qualification_rule** | **str** |  | [optional] 
**evidence_truncated** | **bool** |  | [optional] [default to False]
**duration_ms** | **float** |  | [optional] 
**candidates** | [**List[AssociationCandidate]**](AssociationCandidate.md) |  | [optional] 
**candidates_truncated** | **bool** |  | [optional] [default to False]
**candidates_omitted_count** | **int** |  | [optional] 
**recall_minimum** | **float** |  | [optional] 
**score_availability** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.association_detail import AssociationDetail

# TODO update the JSON string below
json = "{}"
# create an instance of AssociationDetail from a JSON string
association_detail_instance = AssociationDetail.from_json(json)
# print the JSON string representation of the object
print(AssociationDetail.to_json())

# convert the object into a dict
association_detail_dict = association_detail_instance.to_dict()
# create an instance of AssociationDetail from a dict
association_detail_from_dict = AssociationDetail.from_dict(association_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


