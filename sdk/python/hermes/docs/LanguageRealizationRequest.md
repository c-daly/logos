# LanguageRealizationRequest

Carry selected meaning without changing its canonical lexical form.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**version** | **int** |  | [optional] [default to 1]
**decision_json** | **str** | Exact canonical LanguageDecision JSON as a string, preserving each timestamp, numeric spelling and Unicode character for the decision digest. | 

## Example

```python
from logos_hermes_sdk.models.language_realization_request import LanguageRealizationRequest

# TODO update the JSON string below
json = "{}"
# create an instance of LanguageRealizationRequest from a JSON string
language_realization_request_instance = LanguageRealizationRequest.from_json(json)
# print the JSON string representation of the object
print(LanguageRealizationRequest.to_json())

# convert the object into a dict
language_realization_request_dict = language_realization_request_instance.to_dict()
# create an instance of LanguageRealizationRequest from a dict
language_realization_request_from_dict = LanguageRealizationRequest.from_dict(language_realization_request_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


