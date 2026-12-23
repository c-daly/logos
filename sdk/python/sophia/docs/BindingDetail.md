# BindingDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'binding']
**status** | **str** |  | 
**binding** | [**BindingReference**](BindingReference.md) |  | [optional] 
**bindings** | [**List[BindingReference]**](BindingReference.md) |  | [optional] [default to []]
**bindings_complete** | **bool** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.binding_detail import BindingDetail

# TODO update the JSON string below
json = "{}"
# create an instance of BindingDetail from a JSON string
binding_detail_instance = BindingDetail.from_json(json)
# print the JSON string representation of the object
print(BindingDetail.to_json())

# convert the object into a dict
binding_detail_dict = binding_detail_instance.to_dict()
# create an instance of BindingDetail from a dict
binding_detail_from_dict = BindingDetail.from_dict(binding_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


