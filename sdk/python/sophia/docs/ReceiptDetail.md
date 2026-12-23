# ReceiptDetail

Admission receipt and metadata. Material is requested separately.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**kind** | **str** |  | [default to 'receipt']
**experience_kind** | **str** |  | [optional] 
**source** | **str** |  | [optional] 
**role** | **str** |  | [optional] 
**codec_version** | **str** |  | [optional] 
**whole_digest** | **str** |  | [optional] 
**material_digest** | **str** |  | [optional] 
**material_members_digest** | **str** |  | [optional] 
**cue_members_digest** | **str** |  | [optional] 
**time_digest** | **str** |  | [optional] 
**status** | **str** |  | 

## Example

```python
from logos_sophia_sdk.models.receipt_detail import ReceiptDetail

# TODO update the JSON string below
json = "{}"
# create an instance of ReceiptDetail from a JSON string
receipt_detail_instance = ReceiptDetail.from_json(json)
# print the JSON string representation of the object
print(ReceiptDetail.to_json())

# convert the object into a dict
receipt_detail_dict = receipt_detail_instance.to_dict()
# create an instance of ReceiptDetail from a dict
receipt_detail_from_dict = ReceiptDetail.from_dict(receipt_detail_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


