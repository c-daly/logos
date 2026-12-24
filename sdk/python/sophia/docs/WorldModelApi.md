# logos_sophia_sdk.WorldModelApi

All URIs are relative to *http://localhost:8000*

Method | HTTP request | Description
------------- | ------------- | -------------
[**get_state**](WorldModelApi.md#get_state) | **GET** /state | Read current world state
[**list_cwm_state_history**](WorldModelApi.md#list_cwm_state_history) | **GET** /state/cwm | List recent CWM state emissions
[**list_persisted_cwm_states**](WorldModelApi.md#list_persisted_cwm_states) | **GET** /cwm | List persisted CWM states


# **get_state**
> StateResponse get_state()

Read current world state

Read the current HCG state snapshot. The state object is empty before a state is recorded.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.state_response import StateResponse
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
    api_instance = logos_sophia_sdk.WorldModelApi(api_client)

    try:
        # Read current world state
        api_response = api_instance.get_state()
        print("The response of WorldModelApi->get_state:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling WorldModelApi->get_state: %s\n" % e)
```



### Parameters

This endpoint does not need any parameter.

### Return type

[**StateResponse**](StateResponse.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Current state snapshot |  -  |
**401** | Unauthorized |  -  |
**500** | Internal server error |  -  |
**503** | HCG unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **list_cwm_state_history**
> CWMStateListResponse list_cwm_state_history(model_type=model_type, limit=limit)

List recent CWM state emissions

Read the process-local history of CWM-A emissions used for diagnostics.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.cwm_state_list_response import CWMStateListResponse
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
    api_instance = logos_sophia_sdk.WorldModelApi(api_client)
    model_type = 'model_type_example' # str | Filter by model type. CWM_A is the only type currently emitted by this route. (optional)
    limit = 100 # int |  (optional) (default to 100)

    try:
        # List recent CWM state emissions
        api_response = api_instance.list_cwm_state_history(model_type=model_type, limit=limit)
        print("The response of WorldModelApi->list_cwm_state_history:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling WorldModelApi->list_cwm_state_history: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **model_type** | **str**| Filter by model type. CWM_A is the only type currently emitted by this route. | [optional] 
 **limit** | **int**|  | [optional] [default to 100]

### Return type

[**CWMStateListResponse**](CWMStateListResponse.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Recent CWM state emissions |  -  |
**401** | Unauthorized |  -  |
**422** | Invalid filter or limit |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **list_persisted_cwm_states**
> CWMStateListResponse list_persisted_cwm_states(types=types, after_timestamp=after_timestamp, limit=limit)

List persisted CWM states

Read CWM records persisted in Neo4j.

### Example

* Bearer (JWT) Authentication (bearerAuth):

```python
import logos_sophia_sdk
from logos_sophia_sdk.models.cwm_state_list_response import CWMStateListResponse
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
    api_instance = logos_sophia_sdk.WorldModelApi(api_client)
    types = 'types_example' # str | Comma-separated CWM type filters (cwm_a, cwm_g, cwm_e). (optional)
    after_timestamp = 'after_timestamp_example' # str | ISO timestamp cutoff. (optional)
    limit = 20 # int |  (optional) (default to 20)

    try:
        # List persisted CWM states
        api_response = api_instance.list_persisted_cwm_states(types=types, after_timestamp=after_timestamp, limit=limit)
        print("The response of WorldModelApi->list_persisted_cwm_states:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling WorldModelApi->list_persisted_cwm_states: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **types** | **str**| Comma-separated CWM type filters (cwm_a, cwm_g, cwm_e). | [optional] 
 **after_timestamp** | **str**| ISO timestamp cutoff. | [optional] 
 **limit** | **int**|  | [optional] [default to 20]

### Return type

[**CWMStateListResponse**](CWMStateListResponse.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Persisted CWM state records |  -  |
**401** | Unauthorized |  -  |
**422** | Invalid timestamp or limit |  -  |
**500** | Internal server error |  -  |
**503** | CWM persistence unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

