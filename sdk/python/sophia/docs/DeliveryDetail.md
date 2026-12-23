# DeliveryDetail


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'delivery']
**status** | **str** |  | 
**queue_event_id** | **str** |  | [optional] 
**provider_request_id** | **str** |  | [optional] 
**source** | **str** |  | [optional] 
**role** | **str** |  | [optional] 
**payload_kind** | **str** |  | [optional] 
**context_generation** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.delivery_detail import DeliveryDetail

# TODO update the JSON string below
json = "{}"
# create an instance of DeliveryDetail from a JSON string
delivery_detail_instance = DeliveryDetail.from_json(json)
# print the JSON string representation of the object
print(DeliveryDetail.to_json())

# convert the object into a dict
delivery_detail_dict = delivery_detail_instance.to_dict()
# create an instance of DeliveryDetail from a dict
delivery_detail_from_dict = DeliveryDetail.from_dict(delivery_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


