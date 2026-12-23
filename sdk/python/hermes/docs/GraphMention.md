# GraphMention

A mention resolved to a specific graph object.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**index** | **int** |  | 
**name** | **str** |  | 
**node_uuid** | **str** |  | 

## Example

```python
from logos_hermes_sdk.models.graph_mention import GraphMention

# TODO update the JSON string below
json = "{}"
# create an instance of GraphMention from a JSON string
graph_mention_instance = GraphMention.from_json(json)
# print the JSON string representation of the object
print(GraphMention.to_json())

# convert the object into a dict
graph_mention_dict = graph_mention_instance.to_dict()
# create an instance of GraphMention from a dict
graph_mention_from_dict = GraphMention.from_dict(graph_mention_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


