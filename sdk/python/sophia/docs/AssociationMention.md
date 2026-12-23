# AssociationMention


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**node_uuid** | **str** |  | 
**name** | **str** |  | 
**type** | **str** |  | 

## Example

```python
from logos_sophia_sdk.models.association_mention import AssociationMention

# TODO update the JSON string below
json = "{}"
# create an instance of AssociationMention from a JSON string
association_mention_instance = AssociationMention.from_json(json)
# print the JSON string representation of the object
print(AssociationMention.to_json())

# convert the object into a dict
association_mention_dict = association_mention_instance.to_dict()
# create an instance of AssociationMention from a dict
association_mention_from_dict = AssociationMention.from_dict(association_mention_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


