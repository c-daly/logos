# ConversationUtterance

An admitted conversation utterance, identified by its journal occurrence.

## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**event_id** | **str** |  | 
**life_id** | **str** |  | 
**conversation_id** | **str** |  | 
**request_id** | **str** |  | 
**sequence** | **int** |  | 
**role** | **str** |  | 
**text** | **str** |  | 
**occurred_at** | **datetime** |  | 
**kind** | **str** |  | 
**action_id** | **str** |  | [optional] 
**decision_id** | **str** |  | [optional] 
**decision_digest** | **str** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.conversation_utterance import ConversationUtterance

# TODO update the JSON string below
json = "{}"
# create an instance of ConversationUtterance from a JSON string
conversation_utterance_instance = ConversationUtterance.from_json(json)
# print the JSON string representation of the object
print(ConversationUtterance.to_json())

# convert the object into a dict
conversation_utterance_dict = conversation_utterance_instance.to_dict()
# create an instance of ConversationUtterance from a dict
conversation_utterance_from_dict = ConversationUtterance.from_dict(conversation_utterance_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


