# CheckpointDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'checkpoint']
**operation** | **str** |  | 
**status** | **str** |  | 
**generation** | **str** |  | [optional] 
**sequence** | **int** |  | [optional] 
**size_bytes** | **int** |  | [optional] 
**replayed_count** | **int** |  | [optional] 
**recovered** | **bool** |  | [optional] 
**duration_ms** | **float** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.checkpoint_detail import CheckpointDetail

# TODO update the JSON string below
json = "{}"
# create an instance of CheckpointDetail from a JSON string
checkpoint_detail_instance = CheckpointDetail.from_json(json)
# print the JSON string representation of the object
print(CheckpointDetail.to_json())

# convert the object into a dict
checkpoint_detail_dict = checkpoint_detail_instance.to_dict()
# create an instance of CheckpointDetail from a dict
checkpoint_detail_from_dict = CheckpointDetail.from_dict(checkpoint_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


