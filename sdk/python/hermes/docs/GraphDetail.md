# GraphDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'graph']
**operation** | **str** |  | 
**node_ids** | **List[str]** |  | [optional] [default to []]
**edge_ids** | **List[str]** |  | [optional] [default to []]
**resolved_mentions** | [**List[GraphMention]**](GraphMention.md) |  | [optional] [default to []]
**candidate_count** | **int** |  | [optional] 
**selected** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**distance** | **float** |  | [optional] 
**distance_measure** | **str** |  | [optional] 
**cutoff** | **float** |  | [optional] 

## Example

```python
from logos_hermes_sdk.models.graph_detail import GraphDetail

# TODO update the JSON string below
json = "{}"
# create an instance of GraphDetail from a JSON string
graph_detail_instance = GraphDetail.from_json(json)
# print the JSON string representation of the object
print(GraphDetail.to_json())

# convert the object into a dict
graph_detail_dict = graph_detail_instance.to_dict()
# create an instance of GraphDetail from a dict
graph_detail_from_dict = GraphDetail.from_dict(graph_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


