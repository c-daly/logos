# MaintenanceDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'maintenance']
**job_type** | **str** |  | 
**status** | **str** |  | 
**job_id** | **str** |  | [optional] 
**node_ids** | **List[str]** |  | [optional] [default to []]
**edge_ids** | **List[str]** |  | [optional] [default to []]
**duration_ms** | **float** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.maintenance_detail import MaintenanceDetail

# TODO update the JSON string below
json = "{}"
# create an instance of MaintenanceDetail from a JSON string
maintenance_detail_instance = MaintenanceDetail.from_json(json)
# print the JSON string representation of the object
print(MaintenanceDetail.to_json())

# convert the object into a dict
maintenance_detail_dict = maintenance_detail_instance.to_dict()
# create an instance of MaintenanceDetail from a dict
maintenance_detail_from_dict = MaintenanceDetail.from_dict(maintenance_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


