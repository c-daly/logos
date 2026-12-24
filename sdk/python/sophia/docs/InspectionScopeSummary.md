# InspectionScopeSummary

Counts of owned journal metadata through a captured admission watermark.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**through_sequence** | **int** |  | 
**occurrence_count** | **int** |  | 
**completed_count** | **int** |  | 
**first_sequence** | **int** |  | [optional] 
**last_sequence** | **int** |  | [optional] 
**first_occurred_at** | **datetime** |  | [optional] 
**last_occurred_at** | **datetime** |  | [optional] 
**conversation_count** | **int** |  | 
**request_count** | **int** |  | 
**indexed_count** | **int** |  | 
**role_counts** | **Dict[str, int]** |  | 
**experience_kind_counts** | **Dict[str, int]** |  | 
**source_counts** | **Dict[str, int]** |  | 
**counts_truncated** | **bool** |  | [optional] [default to False]
**association_query_count** | **int** |  | 
**association_status_counts** | **Dict[str, int]** |  | 
**graph_annotation_count** | **int** |  | 
**graph_result_count** | **int** |  | 
**graph_stored_node_count** | **int** |  | 
**graph_stored_edge_count** | **int** |  | 

## Example

```python
from logos_sophia_sdk.models.inspection_scope_summary import InspectionScopeSummary

# TODO update the JSON string below
json = "{}"
# create an instance of InspectionScopeSummary from a JSON string
inspection_scope_summary_instance = InspectionScopeSummary.from_json(json)
# print the JSON string representation of the object
print(InspectionScopeSummary.to_json())

# convert the object into a dict
inspection_scope_summary_dict = inspection_scope_summary_instance.to_dict()
# create an instance of InspectionScopeSummary from a dict
inspection_scope_summary_from_dict = InspectionScopeSummary.from_dict(inspection_scope_summary_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


