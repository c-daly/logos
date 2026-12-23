# AssociationSupport

Retained occurrence cited as eligible association evidence.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**event_id** | **str** |  | 
**proposal_event_id** | **str** |  | [optional] 
**sequence** | **int** |  | 
**whole_digest** | **str** |  | 
**material_members_digest** | **str** |  | [optional] 
**cue_members_digest** | **str** |  | [optional] 

## Example

```python
from logos_hermes_sdk.models.association_support import AssociationSupport

# TODO update the JSON string below
json = "{}"
# create an instance of AssociationSupport from a JSON string
association_support_instance = AssociationSupport.from_json(json)
# print the JSON string representation of the object
print(AssociationSupport.to_json())

# convert the object into a dict
association_support_dict = association_support_instance.to_dict()
# create an instance of AssociationSupport from a dict
association_support_from_dict = AssociationSupport.from_dict(association_support_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


