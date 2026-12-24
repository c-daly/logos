# PlanStep


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**id** | **str** | Action identifier from the HCG | 
**name** | **str** |  | 
**type** | **str** | Node type | 
**action_type** | **str** | Action type | 
**target** | **str** | Action target | [optional] [default to '']

## Example

```python
from logos_sophia_sdk.models.plan_step import PlanStep

# TODO update the JSON string below
json = "{}"
# create an instance of PlanStep from a JSON string
plan_step_instance = PlanStep.from_json(json)
# print the JSON string representation of the object
print(PlanStep.to_json())

# convert the object into a dict
plan_step_dict = plan_step_instance.to_dict()
# create an instance of PlanStep from a dict
plan_step_from_dict = PlanStep.from_dict(plan_step_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


