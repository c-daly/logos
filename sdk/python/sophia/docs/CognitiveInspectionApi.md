# logos_sophia_sdk.CognitiveInspectionApi

All URIs are relative to *http://localhost:8000*

Method | HTTP request | Description
------------- | ------------- | -------------
[**browse_cognitive_scopes**](CognitiveInspectionApi.md#browse_cognitive_scopes) | **GET** /diagnostics/cognition/browse | Browse retained lives, conversations and requests
[**get_cognitive_event**](CognitiveInspectionApi.md#get_cognitive_event) | **GET** /diagnostics/cognition/events/{record_id} | Read an observed cognitive stage
[**get_cognitive_forecasts**](CognitiveInspectionApi.md#get_cognitive_forecasts) | **GET** /diagnostics/cognition/forecasts | Run a read-only forecast report for one Sophia memory life
[**list_cognitive_interactions**](CognitiveInspectionApi.md#list_cognitive_interactions) | **GET** /diagnostics/cognition/interactions | Browse recorded HCG and associative interactions
[**list_cognitive_scopes**](CognitiveInspectionApi.md#list_cognitive_scopes) | **GET** /diagnostics/cognition/scopes | List observed inspection scopes
[**list_cognitive_timeline**](CognitiveInspectionApi.md#list_cognitive_timeline) | **GET** /diagnostics/cognition/timeline | Read the cognitive investigation timeline
[**read_cognitive_event_material**](CognitiveInspectionApi.md#read_cognitive_event_material) | **GET** /diagnostics/cognition/events/{record_id}/readback | Read back identified retained material
[**read_cognitive_event_vector**](CognitiveInspectionApi.md#read_cognitive_event_vector) | **GET** /diagnostics/cognition/events/{record_id}/vectors | Read one actual retained vector


# **browse_cognitive_scopes**
> InspectionBrowsePage browse_cognitive_scopes(kind=kind, life_id=life_id, conversation_id=conversation_id, request_id=request_id, cursor=cursor, limit=limit)

Browse retained lives, conversations and requests

Bounded chronological scope summaries from actual owned journal metadata.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.inspection_browse_page import InspectionBrowsePage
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    kind = life # str |  (optional) (default to life)
    life_id = 'life_id_example' # str |  (optional)
    conversation_id = 'conversation_id_example' # str |  (optional)
    request_id = 'request_id_example' # str |  (optional)
    cursor = 'cursor_example' # str |  (optional)
    limit = 50 # int |  (optional) (default to 50)

    try:
        # Browse retained lives, conversations and requests
        api_response = api_instance.browse_cognitive_scopes(kind=kind, life_id=life_id, conversation_id=conversation_id, request_id=request_id, cursor=cursor, limit=limit)
        print("The response of CognitiveInspectionApi->browse_cognitive_scopes:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->browse_cognitive_scopes: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **kind** | **str**|  | [optional] [default to life]
 **life_id** | **str**|  | [optional] 
 **conversation_id** | **str**|  | [optional] 
 **request_id** | **str**|  | [optional] 
 **cursor** | **str**|  | [optional] 
 **limit** | **int**|  | [optional] [default to 50]

### Return type

[**InspectionBrowsePage**](InspectionBrowsePage.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Bounded scope summaries and explicit coverage. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**422** | Invalid filter or cursor |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **get_cognitive_event**
> InspectionRecord get_cognitive_event(record_id, life_id=life_id)

Read an observed cognitive stage

Resolve an identified producer-owned record and its source references.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.inspection_record import InspectionRecord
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    record_id = 'record_id_example' # str | 
    life_id = 'life_id_example' # str |  (optional)

    try:
        # Read an observed cognitive stage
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
**503** | Inspection state or record validation unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **get_cognitive_forecasts**
> ForecastReport get_cognitive_forecasts(life_id=life_id, start_sequence=start_sequence, end_sequence=end_sequence)

Run a read-only forecast report for one Sophia memory life

Return at most 5000 reviewed choices, ordered by journal sequence.
The inclusive interval selects reviews to display. Earlier observations
still inform each estimate through the original judgment cutoff.
No raw facts, execution identifiers or journal payloads are returned.


### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.forecast_report import ForecastReport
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    life_id = 'life_id_example' # str | Defaults to Sophia's configured life. (optional)
    start_sequence = 1 # int |  (optional) (default to 1)
    end_sequence = 56 # int | Defaults to the fixed journal high watermark. (optional)

    try:
        # Run a read-only forecast report for one Sophia memory life
        api_response = api_instance.get_cognitive_forecasts(life_id=life_id, start_sequence=start_sequence, end_sequence=end_sequence)
        print("The response of CognitiveInspectionApi->get_cognitive_forecasts:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->get_cognitive_forecasts: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **life_id** | **str**| Defaults to Sophia&#39;s configured life. | [optional] 
 **start_sequence** | **int**|  | [optional] [default to 1]
 **end_sequence** | **int**| Defaults to the fixed journal high watermark. | [optional] 

### Return type

[**ForecastReport**](ForecastReport.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Decision-time estimates and comparison directions for reviewed choices. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**404** | Unknown memory life |  -  |
**422** | Invalid bounds or more than 5000 matching reviews |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **list_cognitive_interactions**
> InspectionPage list_cognitive_interactions(life_id=life_id, conversation_id=conversation_id, request_id=request_id, cursor=cursor, limit=limit)

Browse recorded HCG and associative interactions

Read actual graph annotations, bindings and association outcomes from the retained journal.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.inspection_page import InspectionPage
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    life_id = 'life_id_example' # str |  (optional)
    conversation_id = 'conversation_id_example' # str |  (optional)
    request_id = 'request_id_example' # str |  (optional)
    cursor = 'cursor_example' # str |  (optional)
    limit = 20 # int |  (optional) (default to 20)

    try:
        # Browse recorded HCG and associative interactions
        api_response = api_instance.list_cognitive_interactions(life_id=life_id, conversation_id=conversation_id, request_id=request_id, cursor=cursor, limit=limit)
        print("The response of CognitiveInspectionApi->list_cognitive_interactions:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->list_cognitive_interactions: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **life_id** | **str**|  | [optional] 
 **conversation_id** | **str**|  | [optional] 
 **request_id** | **str**|  | [optional] 
 **cursor** | **str**|  | [optional] 
 **limit** | **int**|  | [optional] [default to 20]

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
**200** | Actual retained interaction records. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**422** | Invalid filter or cursor |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **list_cognitive_scopes**
> InspectionScopePage list_cognitive_scopes(kind=kind, life_id=life_id, conversation_id=conversation_id, cursor=cursor, limit=limit)

List observed inspection scopes

List available life, conversation, or request identities without modifying cognition.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.inspection_scope_page import InspectionScopePage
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    kind = life # str |  (optional) (default to life)
    life_id = 'life_id_example' # str |  (optional)
    conversation_id = 'conversation_id_example' # str |  (optional)
    cursor = 'cursor_example' # str | Opaque continuation cursor for these same filters. (optional)
    limit = 50 # int |  (optional) (default to 50)

    try:
        # List observed inspection scopes
        api_response = api_instance.list_cognitive_scopes(kind=kind, life_id=life_id, conversation_id=conversation_id, cursor=cursor, limit=limit)
        print("The response of CognitiveInspectionApi->list_cognitive_scopes:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->list_cognitive_scopes: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **kind** | **str**|  | [optional] [default to life]
 **life_id** | **str**|  | [optional] 
 **conversation_id** | **str**|  | [optional] 
 **cursor** | **str**| Opaque continuation cursor for these same filters. | [optional] 
 **limit** | **int**|  | [optional] [default to 50]

### Return type

[**InspectionScopePage**](InspectionScopePage.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Bounded scope page with explicit evidence availability. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**422** | Invalid filter or cursor |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **list_cognitive_timeline**
> InspectionPage list_cognitive_timeline(life_id=life_id, conversation_id=conversation_id, request_id=request_id, after_sequence=after_sequence, cursor=cursor, limit=limit)

Read the cognitive investigation timeline

Return actual observed records from existing owner evidence. The opaque cursor retains the previous snapshot bound and query filters. A fresh query can start after a previously completed high-watermark.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.inspection_page import InspectionPage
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    life_id = 'life_id_example' # str |  (optional)
    conversation_id = 'conversation_id_example' # str |  (optional)
    request_id = 'request_id_example' # str |  (optional)
    after_sequence = 56 # int | Start a fresh snapshot after this life ordinal. Mutually exclusive with cursor. (optional)
    cursor = 'cursor_example' # str | Opaque continuation cursor for these same filters. Mutually exclusive with after_sequence. (optional)
    limit = 50 # int |  (optional) (default to 50)

    try:
        # Read the cognitive investigation timeline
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
 **after_sequence** | **int**| Start a fresh snapshot after this life ordinal. Mutually exclusive with cursor. | [optional] 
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
**200** | Bounded record page, including availability and the captured high-watermark where known. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**422** | Invalid filter or cursor |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **read_cognitive_event_material**
> InspectionReadback read_cognitive_event_material(record_id, life_id=life_id)

Read back identified retained material

Resolve retained material for the selected record through the owning memory interface. Identify actual verified vector readback, journal material, or unavailable content explicitly. This operation is read-only.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.inspection_readback import InspectionReadback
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    record_id = 'record_id_example' # str | 
    life_id = 'life_id_example' # str |  (optional)

    try:
        # Read back identified retained material
        api_response = api_instance.read_cognitive_event_material(record_id, life_id=life_id)
        print("The response of CognitiveInspectionApi->read_cognitive_event_material:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->read_cognitive_event_material: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **record_id** | **str**|  | 
 **life_id** | **str**|  | [optional] 

### Return type

[**InspectionReadback**](InspectionReadback.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Selected occurrence readback with explicit source and availability. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**404** | Record not found in the selected scope |  -  |
**422** | Invalid record identity or scope |  -  |
**503** | Inspection state or readback validation unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **read_cognitive_event_vector**
> InspectionVectorReadback read_cognitive_event_vector(record_id, life_id=life_id, kind=kind, index=index)

Read one actual retained vector

Verify the occurrence receipt and return a selected vector with its retained composition identities.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.inspection_vector_readback import InspectionVectorReadback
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
    api_instance = logos_sophia_sdk.CognitiveInspectionApi(api_client)
    record_id = 'record_id_example' # str | 
    life_id = 'life_id_example' # str |  (optional)
    kind = outer_whole # str |  (optional) (default to outer_whole)
    index = 0 # int |  (optional) (default to 0)

    try:
        # Read one actual retained vector
        api_response = api_instance.read_cognitive_event_vector(record_id, life_id=life_id, kind=kind, index=index)
        print("The response of CognitiveInspectionApi->read_cognitive_event_vector:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling CognitiveInspectionApi->read_cognitive_event_vector: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **record_id** | **str**|  | 
 **life_id** | **str**|  | [optional] 
 **kind** | **str**|  | [optional] [default to outer_whole]
 **index** | **int**|  | [optional] [default to 0]

### Return type

[**InspectionVectorReadback**](InspectionVectorReadback.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Verified vector or explicit unavailability. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**404** | Unknown observation |  -  |
**422** | Invalid vector selection |  -  |
**503** | Inspection state unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

