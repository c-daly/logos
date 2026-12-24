# logos_hermes_sdk.LanguageRealizationApi

All URIs are relative to *http://localhost:8080*

Method | HTTP request | Description
------------- | ------------- | -------------
[**realize_language_decision**](LanguageRealizationApi.md#realize_language_decision) | **POST** /language/realize | Realize a selected language decision


# **realize_language_decision**
> LanguageRealization realize_language_decision(language_realization_request)

Realize a selected language decision

Express already selected meaning as deterministic text. The caller owns the decision, conversation and use of the returned text. Supply the exact canonical LanguageDecision JSON as a string to preserve its digest and the lexical precision of its selected meaning.

### Example

* Bearer Authentication (bearerAuth):

```python
import logos_hermes_sdk
from logos_hermes_sdk.models.language_realization import LanguageRealization
from logos_hermes_sdk.models.language_realization_request import LanguageRealizationRequest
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
    api_instance = logos_hermes_sdk.LanguageRealizationApi(api_client)
    language_realization_request = logos_hermes_sdk.LanguageRealizationRequest() # LanguageRealizationRequest | 

    try:
        # Realize a selected language decision
        api_response = api_instance.realize_language_decision(language_realization_request)
        print("The response of LanguageRealizationApi->realize_language_decision:\n")
        pprint(api_response)
    except Exception as e:
        print("Exception when calling LanguageRealizationApi->realize_language_decision: %s\n" % e)
```



### Parameters


Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **language_realization_request** | [**LanguageRealizationRequest**](LanguageRealizationRequest.md)|  | 

### Return type

[**LanguageRealization**](LanguageRealization.md)

### Authorization

[bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: application/json
 - **Accept**: application/json

### HTTP response details

| Status code | Description | Response headers |
|-------------|-------------|------------------|
**200** | Realized text, exact decision identity and renderer version. |  -  |
**401** | Unauthorized |  -  |
**403** | Invalid authentication token |  -  |
**422** | Invalid language decision |  -  |
**503** | Authorization unavailable |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

