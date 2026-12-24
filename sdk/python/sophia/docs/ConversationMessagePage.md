# ConversationMessagePage

Read-only page of completed utterances within one continuing life.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**version** | **int** |  | [optional] [default to 1]
**life_id** | **str** |  | 
**conversation_id** | **str** |  | 
**through_sequence** | **int** |  | 
**next_sequence** | **int** |  | 
**has_more** | **bool** |  | 
**messages** | [**List[ConversationUtterance]**](ConversationUtterance.md) |  | 

## Example

```python
from logos_sophia_sdk.models.conversation_message_page import ConversationMessagePage

# TODO update the JSON string below
json = "{}"
# create an instance of ConversationMessagePage from a JSON string
conversation_message_page_instance = ConversationMessagePage.from_json(json)
# print the JSON string representation of the object
print(ConversationMessagePage.to_json())

# convert the object into a dict
conversation_message_page_dict = conversation_message_page_instance.to_dict()
# create an instance of ConversationMessagePage from a dict
conversation_message_page_from_dict = ConversationMessagePage.from_dict(conversation_message_page_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


