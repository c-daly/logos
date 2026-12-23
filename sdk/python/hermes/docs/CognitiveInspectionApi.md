# logos_hermes_sdk.CognitiveInspectionApi

All URIs are relative to *http://localhost:8080*

Method | HTTP request | Description
------------- | ------------- | -------------
[**get_cognitive_event**](CognitiveInspectionApi.md#get_cognitive_event) | **GET** /diagnostics/cognition/events/{record_id} | Read a Hermes cognitive evidence record
[**list_cognitive_timeline**](CognitiveInspectionApi.md#list_cognitive_timeline) | **GET** /diagnostics/cognition/timeline | Read the Hermes cognitive investigation timeline


# **get_cognitive_event**
> InspectionRecord get_cognitive_event(record_id, life_id=life_id)

Read a Hermes cognitive evidence record

Resolve an identified producer-owned record and its actual source references.

### Example

* Bearer Authentication (bearerAuth):

```python
import logos_hermes_sdk
from logos_hermes_sdk.models.inspection_record import InspectionRecord
from logos_hermes_sdk.rest import ApiException
from pprint import pprint

# Defining the host is optional and defaults to http://localhost:8080
# See configuration.py for a list of all supported configuration parameters.
configuration = logos_hermes_sdk.Configuration(
    host = "http://localhost:8080"
)

# The client must configure the authentication and authorization parameters
# in accordance with the API server security policy.
# Examples for each auth method are provided below, use the example that
# satisfies your auth use case.

# Configure Bearer authorization: bearerAuth
configuration = logos_hermes_sdk.Configuration(
    access_token = os.environ["BEARER_TOKEN"]
)

# Enter a context with an instance of the API client
with logos_hermes_sdk.ApiClient(configuration) as api_client:
    # Create an instance of the API class
    api_instance = logos_hermes_sdk.CognitiveInspectionApi(api_client)
    record_id = 'record_id_example' # str | 
    life_id = 'life_id_example' # str |  (optional)

    try:
        # Read a Hermes cognitive evidence record
        api_response = api_instance.get_cognitive_event(record_id, life_id=life_id)
        print("The response of CognitiveInspectionApi->get_cognitive_event:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->get_cognitive_event: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **record_id** | **str**|  | 
 **life_id** | **str**|  | [optional] 

### Return type

[**InspectionRecord**](InspectionRecord.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Recorded stage, outcome and source references. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**404** | Record not found in the selected scope |  -  |
**422** | Invalid record identity or scope |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **list_cognitive_timeline**
> InspectionPage list_cognitive_timeline(life_id=life_id, conversation_id=conversation_id, request_id=request_id, after_sequence=after_sequence, cursor=cursor, limit=limit)

Read the Hermes cognitive investigation timeline

Return actual recorded producer and context-consumption outcomes with bounded continuation.

### Example

* Bearer Authentication (bearerAuth):

```python
import logos_hermes_sdk
from logos_hermes_sdk.models.inspection_page import InspectionPage
from logos_hermes_sdk.rest import ApiException
from pprint import pprint

# Defining the host is optional and defaults to http://localhost:8080
# See configuration.py for a list of all supported configuration parameters.
configuration = logos_hermes_sdk.Configuration(
    host = "http://localhost:8080"
)

# The client must configure the authentication and authorization parameters
# in accordance with the API server security policy.
# Examples for each auth method are provided below, use the example that
# satisfies your auth use case.

# Configure Bearer authorization: bearerAuth
configuration = logos_hermes_sdk.Configuration(
    access_token = os.environ["BEARER_TOKEN"]
)

# Enter a context with an instance of the API client
with logos_hermes_sdk.ApiClient(configuration) as api_client:
    # Create an instance of the API class
    api_instance = logos_hermes_sdk.CognitiveInspectionApi(api_client)
    life_id = 'life_id_example' # str |  (optional)
    conversation_id = 'conversation_id_example' # str |  (optional)
    request_id = 'request_id_example' # str |  (optional)
    after_sequence = 56 # int | Optional continuation by life ordinal when supported by the producer. Mutually exclusive with cursor. (optional)
    cursor = 'cursor_example' # str | Opaque continuation cursor for these same filters. Mutually exclusive with after_sequence. (optional)
    limit = 50 # int |  (optional) (default to 50)

    try:
        # Read the Hermes cognitive investigation timeline
        api_response = api_instance.list_cognitive_timeline(life_id=life_id, conversation_id=conversation_id, request_id=request_id, after_sequence=after_sequence, cursor=cursor, limit=limit)
        print("The response of CognitiveInspectionApi->list_cognitive_timeline:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->list_cognitive_timeline: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **life_id** | **str**|  | [optional] 
 **conversation_id** | **str**|  | [optional] 
 **request_id** | **str**|  | [optional] 
 **after_sequence** | **int**| Optional continuation by life ordinal when supported by the producer. Mutually exclusive with cursor. | [optional] 
 **cursor** | **str**| Opaque continuation cursor for these same filters. Mutually exclusive with after_sequence. | [optional] 
 **limit** | **int**|  | [optional] [default to 50]

### Return type

[**InspectionPage**](InspectionPage.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Bounded record page with explicit capture availability. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**422** | Invalid or unsupported filter or cursor |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

