# RunManifest


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**run_id** | **str** |  | 
**corpus_version** | **str** |  | 
**protocol_version** | **str** |  | 
**profile** | **str** |  | 
**started_at** | **datetime** |  | 
**completed_at** | **datetime** |  | [optional] 
**revisions** | **Dict[str, str]** |  | 
**artifacts** | [**List[ArtifactReference]**](ArtifactReference.md) |  | [optional] [default to []]
**settings** | **Dict[str, object]** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.run_manifest import RunManifest

# TODO update the JSON string below
json = "{}"
# create an instance of RunManifest from a JSON string
run_manifest_instance = RunManifest.from_json(json)
# print the JSON string representation of the object
print(RunManifest.to_json())

# convert the object into a dict
run_manifest_dict = run_manifest_instance.to_dict()
# create an instance of RunManifest from a dict
run_manifest_from_dict = RunManifest.from_dict(run_manifest_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


