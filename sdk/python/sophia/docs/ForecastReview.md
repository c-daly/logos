# ForecastReview


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**sequence** | **int** |  | 
**occurred_at** | **datetime** |  | 
**kind** | **str** |  | 
**source** | **str** |  | 
**status** | **str** |  | 
**critic_positive** | **bool** |  | 
**prediction** | **bool** |  | [optional] 
**probability** | **float** |  | [optional] 
**support** | **int** |  | [optional] 
**actual** | **bool** |  | [optional] 
**actor_positive** | **bool** |  | [optional] 
**same_signal_positive** | **bool** |  | [optional] 
**context_positive** | **bool** |  | [optional] 

## Example

```python
from logos_sophia_sdk.models.forecast_review import ForecastReview

# TODO update the JSON string below
json = "{}"
# create an instance of ForecastReview from a JSON string
forecast_review_instance = ForecastReview.from_json(json)
# print the JSON string representation of the object
print(ForecastReview.to_json())

# convert the object into a dict
forecast_review_dict = forecast_review_instance.to_dict()
# create an instance of ForecastReview from a dict
forecast_review_from_dict = ForecastReview.from_dict(forecast_review_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


