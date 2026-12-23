# BaselineRun

Run identity and case outcomes, kept alongside immutable artifacts.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**schema_version** | **int** |  | [optional] [default to 1]
**manifest** | [**RunManifest**](RunManifest.md) |  | 
**cases** | [**List[CaseResult]**](CaseResult.md) |  | 

## Example

```python
from logos_sophia_sdk.models.baseline_run import BaselineRun

# TODO update the JSON string below
json = "{}"
# create an instance of BaselineRun from a JSON string
baseline_run_instance = BaselineRun.from_json(json)
# print the JSON string representation of the object
print(BaselineRun.to_json())

# convert the object into a dict
baseline_run_dict = baseline_run_instance.to_dict()
# create an instance of BaselineRun from a dict
baseline_run_from_dict = BaselineRun.from_dict(baseline_run_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


