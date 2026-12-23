# BodyDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'body']
**operation** | **str** |  | 
**status** | **str** |  | 
**goal** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**candidates** | [**List[EvidenceReference]**](EvidenceReference.md) |  | [optional] [default to []]
**selected** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**intent** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**observation** | [**EvidenceReference**](EvidenceReference.md) |  | [optional] 
**measured_effect** | **float** |  | [optional] 
**effect_unit** | **str** |  | [optional] 

## Example

```python
from logos_hermes_sdk.models.body_detail import BodyDetail

# TODO update the JSON string below
json = "{}"
# create an instance of BodyDetail from a JSON string
body_detail_instance = BodyDetail.from_json(json)
# print the JSON string representation of the object
print(BodyDetail.to_json())

# convert the object into a dict
body_detail_dict = body_detail_instance.to_dict()
# create an instance of BodyDetail from a dict
body_detail_from_dict = BodyDetail.from_dict(body_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


