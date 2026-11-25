# BookBatchRequest


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**isbns** | **List[str]** | ISBN-10s or ISBN-13s, hyphens allowed. Up to 25 on Standard, 100 on Pro and 500 on Business; the API refuses more with a 400. | 
**include** | **List[str]** | Fields left out by default. Add \&quot;otherEditions\&quot; to get each book&#39;s other editions (Pro and above). | [optional] 

## Example

```python
from isbnlab.models.book_batch_request import BookBatchRequest

# TODO update the JSON string below
json = "{}"
# create an instance of BookBatchRequest from a JSON string
book_batch_request_instance = BookBatchRequest.from_json(json)
# print the JSON string representation of the object
print(BookBatchRequest.to_json())

# convert the object into a dict
book_batch_request_dict = book_batch_request_instance.to_dict()
# create an instance of BookBatchRequest from a dict
book_batch_request_from_dict = BookBatchRequest.from_dict(book_batch_request_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


