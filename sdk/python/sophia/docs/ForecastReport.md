# ForecastReport


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**life_id** | **str** |  | 
**high_watermark** | **int** |  | 
**pending_rows** | **int** |  | 
**reviews** | [**List[ForecastReview]**](ForecastReview.md) |  | 

## Example

```python
from logos_sophia_sdk.models.forecast_report import ForecastReport

# TODO update the JSON string below
json = "{}"
# create an instance of ForecastReport from a JSON string
forecast_report_instance = ForecastReport.from_json(json)
# print the JSON string representation of the object
print(ForecastReport.to_json())

# convert the object into a dict
forecast_report_dict = forecast_report_instance.to_dict()
# create an instance of ForecastReport from a dict
forecast_report_from_dict = ForecastReport.from_dict(forecast_report_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


