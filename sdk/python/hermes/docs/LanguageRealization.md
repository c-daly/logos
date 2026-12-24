# LanguageRealization

Linguistic realization of a selected decision, with source identity.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**version** | **int** |  | [optional] [default to 1]
**decision_id** | **str** |  | 
**decision_digest** | **str** |  | 
**renderer_version** | **str** |  | 
**text** | **str** |  | 

## Example

```python
from logos_hermes_sdk.models.language_realization import LanguageRealization

# TODO update the JSON string below
json = "{}"
# create an instance of LanguageRealization from a JSON string
language_realization_instance = LanguageRealization.from_json(json)
# print the JSON string representation of the object
print(LanguageRealization.to_json())

# convert the object into a dict
language_realization_dict = language_realization_instance.to_dict()
# create an instance of LanguageRealization from a dict
language_realization_from_dict = LanguageRealization.from_dict(language_realization_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


