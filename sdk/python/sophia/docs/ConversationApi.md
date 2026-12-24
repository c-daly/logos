# logos_sophia_sdk.ConversationApi

All URIs are relative to *http://localhost:8000*

Method | HTTP request | Description
------------- | ------------- | -------------
[**list_conversation_messages**](ConversationApi.md#list_conversation_messages) | **GET** /conversations/messages | Replay completed conversation utterances


# **list_conversation_messages**
> ConversationMessagePage list_conversation_messages(conversation_id, life_id=life_id, after_sequence=after_sequence, limit=limit)

Replay completed conversation utterances

Read a bounded page of actual retained utterances for the active continuing life, including realized follow-up communications. Advance using next_sequence, even when messages is empty. When has_more is false, the cursor has reached the completed journal snapshot.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.conversation_message_page import ConversationMessagePage
from logos_sophia_sdk.rest import ApiException
from pprint import pprint

# Defining the host is optional and defaults to http://localhost:8000
# See configuration.py for a list of all supported configuration parameters.
configuration = logos_sophia_sdk.Configuration(
    host = "http://localhost:8000"
)

# The client must configure the authentication and authorization parameters
# in accordance with the API server security policy.
# Examples for each auth method are provided below, use the example that
# satisfies your auth use case.

# Configure Bearer authorization (JWT): bearerAuth
configuration = logos_sophia_sdk.Configuration(
    access_token = os.environ["BEARER_TOKEN"]
)

# Enter a context with an instance of the API client
with logos_sophia_sdk.ApiClient(configuration) as api_client:
    # Create an instance of the API class
    api_instance = logos_sophia_sdk.ConversationApi(api_client)
    conversation_id = 'conversation_id_example' # str | 
    life_id = 'life_id_example' # str | Previously returned life identity, to prevent crossing lives during replay. (optional)
    after_sequence = 0 # int |  (optional) (default to 0)
    limit = 50 # int |  (optional) (default to 50)

    try:
        # Replay completed conversation utterances
        api_response = api_instance.list_conversation_messages(conversation_id, life_id=life_id, after_sequence=after_sequence, limit=limit)
        print("The response of ConversationApi->list_conversation_messages:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling ConversationApi->list_conversation_messages: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **conversation_id** | **str**|  | 
 **life_id** | **str**| Previously returned life identity, to prevent crossing lives during replay. | [optional] 
 **after_sequence** | **int**|  | [optional] [default to 0]
 **limit** | **int**|  | [optional] [default to 50]

### Return type

[**ConversationMessagePage**](ConversationMessagePage.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Completed conversation page with the next journal cursor. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**404** | Requested life is not retained or available |  -  |
**409** | Life or journal cursor disagrees with the active scope |  -  |
**422** | Invalid scope or cursor |  -  |
**503** | Conversation owner unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

