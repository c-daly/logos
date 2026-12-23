# AssociationContribution

Actual contribution from one decoded supporting occurrence.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**event_id** | **str** |  | 
**annotation_event_id** | **str** |  | 
**sequence** | **int** |  | 
**whole_digest** | **str** |  | 
**occurred_at** | **datetime** |  | 
**source** | **str** |  | 
**role** | **str** |  | 
**text** | **str** |  | [optional] 
**mentions** | [**List[AssociationMention]**](AssociationMention.md) |  | [optional] [default to []]

## Example

```python
from logos_sophia_sdk.models.association_contribution import AssociationContribution

# TODO update the JSON string below
json = "{}"
# create an instance of AssociationContribution from a JSON string
association_contribution_instance = AssociationContribution.from_json(json)
# print the JSON string representation of the object
print(AssociationContribution.to_json())

# convert the object into a dict
association_contribution_dict = association_contribution_instance.to_dict()
# create an instance of AssociationContribution from a dict
association_contribution_from_dict = AssociationContribution.from_dict(association_contribution_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


