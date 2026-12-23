# ArtifactReference


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**id** | **str** |  | 
**path** | **str** |  | 
**sha256** | **str** |  | 
**media_type** | **str** |  | 

## Example

```python
from logos_sophia_sdk.models.artifact_reference import ArtifactReference

# TODO update the JSON string below
json = "{}"
# create an instance of ArtifactReference from a JSON string
artifact_reference_instance = ArtifactReference.from_json(json)
# print the JSON string representation of the object
print(ArtifactReference.to_json())

# convert the object into a dict
artifact_reference_dict = artifact_reference_instance.to_dict()
# create an instance of ArtifactReference from a dict
artifact_reference_from_dict = ArtifactReference.from_dict(artifact_reference_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


