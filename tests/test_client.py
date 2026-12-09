from __future__ import annotations

import json

import pytest

import isbnlab
from isbnlab import AuthorsApi, BooksApi, GenresApi, IsbnApi, PublishersApi, SubjectsApi
from isbnlab.exceptions import ApiException, ForbiddenException, NotFoundException


def test_book_by_isbn_sends_bearer_token_and_reads_every_part(respond):
    client, pool = respond("book.json")

    book = BooksApi(client).get_book_by_isbn("9780765302304")

    assert pool.last["method"] == "GET"
    assert pool.last_path == "/api/book/isbn/9780765302304"
    assert pool.last["headers"]["Authorization"] == "Bearer test-token"
    assert pool.last["headers"]["Accept"] == "application/json"

    assert isinstance(book, isbnlab.Book)
    assert book.id == 15596406
    assert book.title == "The Gathering Storm"
    assert book.authors[0].name == "Robert Jordan"
    assert book.authors[0].id == 3705408
    assert book.publish_date.year == 2009
    assert book.series.name == "Wheel of time"
    assert book.series.number == 12
    assert book.series.next_book.title == "Memory of Light"
    assert all(isinstance(e, isbnlab.EditionRef) for e in book.other_editions)
    assert book.isbn_model.isbn10_formatted == "0-7653-0230-6"


def test_books_by_isbns_posts_the_isbns_and_returns_the_books_found(respond):
    client, pool = respond("books-batch.json")

    books = BooksApi(client).get_books_by_isbns(
        isbnlab.BookBatchRequest(isbns=["9780765302304", "978-0-00-000000-2", "9781234567897"])
    )

    assert pool.last["method"] == "POST"
    assert pool.last_path == "/api/batch/book"
    assert pool.last["headers"]["Authorization"] == "Bearer test-token"
    assert pool.last["headers"]["Content-Type"] == "application/json"
    assert json.loads(pool.last["body"]) == {"isbns": ["9780765302304", "978-0-00-000000-2", "9781234567897"]}

    # Misses are left out, so match by ISBN, not by position.
    assert [b.isbn13 for b in books] == ["9780765302304", "9780000000002"]
    assert all(isinstance(b, isbnlab.Book) for b in books)
    assert books[0].other_editions is None
    assert books[0].other_editions_count == 2


def test_books_by_isbns_sends_include(respond):
    client, pool = respond(body=[])

    books = BooksApi(client).get_books_by_isbns(
        isbnlab.BookBatchRequest(isbns=["9780765302304"], include=["otherEditions"])
    )

    assert books == []
    assert json.loads(pool.last["body"]) == {"isbns": ["9780765302304"], "include": ["otherEditions"]}


def test_books_by_isbns_leaves_the_batch_size_to_the_server(respond):
    # Internal tokens may send more than the public 500.
    client, pool = respond(body=[])

    BooksApi(client).get_books_by_isbns(isbnlab.BookBatchRequest(isbns=["9780765302304"] * 1000))

    assert len(json.loads(pool.last["body"])["isbns"]) == 1000


def test_a_book_with_most_fields_empty_still_loads(respond):
    client, _ = respond("book-sparse.json")

    book = BooksApi(client).get_book_by_isbn("9780000000002")

    assert book.title == "A Sparse Book"
    assert book.ratings is None
    assert book.contributors is None
    assert book.publish_date is None
    assert book.series is None
    assert book.authors == []


def test_values_the_api_adds_later_do_not_break_loading(respond):
    client, _ = respond(body={
        "isbn13": "9780000000002",
        "title": "New Values",
        "publishDatePrecision": "season",
        "contributors": [{"name": "A. Person", "role": "foreword"}],
        "series": {"name": "Some Series", "kind": "anthology", "otherSeries": []},
    })

    book = BooksApi(client).get_book_by_isbn("9780000000002")

    assert book.publish_date_precision == "season"
    assert book.contributors[0].role == "foreword"
    assert book.series.kind == "anthology"


def test_search_sends_paging_parameters(respond):
    client, pool = respond("book-search.json")

    books = BooksApi(client).search_books("gathering storm", limit=5, page=2, max_results=100)

    assert pool.last_path == "/api/search/book/gathering%20storm"
    assert pool.last_query == "limit=5&page=2&max_results=100"
    assert books and all(isinstance(b, isbnlab.Book) for b in books)


def test_search_leaves_a_large_limit_to_the_server(respond):
    # The API clamps limit to its public maximum; the client must not refuse a larger one.
    client, pool = respond("book-search.json")

    BooksApi(client).search_books("gathering storm", limit=50)

    assert pool.last_query == "limit=50"


def test_cover_and_editions(respond):
    client, pool = respond("book-cover.json")
    cover = BooksApi(client).get_book_cover_by_isbn("9780765302304")
    assert pool.last_path == "/api/book/cover/isbn/9780765302304"
    assert cover.covers[0].startswith("https://")

    client, pool = respond("book-editions.json")
    editions = BooksApi(client).get_editions_by_isbn("9780765302304")
    assert pool.last_path == "/api/editions/isbn/9780765302304"
    assert editions.other_editions and all(isinstance(e, isbnlab.EditionRef) for e in editions.other_editions)


def test_author_lookup_reads_photos_as_objects(respond):
    client, pool = respond("author.json")

    author = AuthorsApi(client).get_author("3705408")

    assert pool.last_path == "/api/author/3705408"
    assert author.name == "Robert Jordan"
    assert author.id == 3705408
    assert isinstance(author.photos[0], isbnlab.AuthorPhoto)
    assert author.photos[0].width == 330


def test_publisher_subject_and_genre_lookups(respond):
    client, pool = respond("publishers-by-prefix.json")
    publishers = PublishersApi(client).get_publishers_by_prefix("978-0-7653")
    assert pool.last_path == "/api/publisher/prefix/978-0-7653"
    assert len(publishers) == 2 and all(isinstance(p, isbnlab.Publisher) for p in publishers)
    assert publishers[0].id == 5569 and publishers[0].prefix == "978-0-7653"

    client, _ = respond("publisher.json")
    publisher = PublishersApi(client).get_publisher("1")
    assert isinstance(publisher, isbnlab.Publisher)
    assert publisher.id == 1 and publisher.prefix == "978-0-04"

    client, _ = respond("subject.json")
    subject = SubjectsApi(client).get_subject("1")
    assert isinstance(subject, isbnlab.Subject)
    assert subject.id == 2604

    client, pool = respond("genre.json")
    genre = GenresApi(client).find_genre("FIC009000")
    assert isinstance(genre, isbnlab.Genre)
    assert genre.bisac_code
    assert genre.id == 1495


def test_isbn_tools(respond):
    client, pool = respond("isbn-details.json")

    details = IsbnApi(client).parse_isbn("9780765302304")

    assert pool.last_path == "/api/isbn/isbn-lookup/9780765302304"
    assert details.isbn10 == "0765302306"
    assert details.isbn13_formatted == "978-0-7653-0230-4"
    assert details.registration_group_name == "English language"


@pytest.mark.parametrize(
    "status, exception, detail",
    [
        (404, NotFoundException, "Book not found."),
        (403, ForbiddenException, "This endpoint needs a Standard or Pro plan."),
        (429, ApiException, "Daily request limit reached."),
    ],
)
def test_errors_carry_status_and_detail(respond, status, exception, detail):
    client, _ = respond(status=status, body={"status": status, "detail": detail}, headers={"Retry-After": "60"})

    with pytest.raises(exception) as raised:
        BooksApi(client).get_book_by_isbn("9780000000000")

    assert raised.value.status == status
    assert detail in raised.value.body
    assert raised.value.headers["Retry-After"] == "60"


def test_the_edition_count_comes_with_every_book(respond):
    client, _ = respond("book.json")

    book = BooksApi(client).get_book_by_isbn("9780765302304")

    assert book.other_editions_count == len(book.other_editions)


def test_a_plan_without_edition_links_gets_the_count_and_the_restriction_headers(respond):
    # Lowercase, as they arrive over HTTP/2.
    client, _ = respond("book-free.json", headers={
        "x-plan-restricted-fields": "otherEditions, previousEdition, nextEdition",
        "x-plan-upgrade": "https://www.isbnlab.com/pricing",
    })

    response = BooksApi(client).get_book_by_isbn_with_http_info("9780765302304")
    book = response.data

    assert book.other_editions is None
    assert book.previous_edition is None
    assert book.next_edition is None
    assert book.other_editions_count == 2
    assert isbnlab.restricted_fields(response) == ["otherEditions", "previousEdition", "nextEdition"]
    assert isbnlab.restricted_fields(response.headers) == ["otherEditions", "previousEdition", "nextEdition"]
    assert isbnlab.upgrade_url(response) == "https://www.isbnlab.com/pricing"


def test_a_full_response_has_no_restricted_fields(respond):
    client, _ = respond("book.json")

    response = BooksApi(client).get_book_by_isbn_with_http_info("9780765302304")

    assert isbnlab.restricted_fields(response) == []
    assert isbnlab.upgrade_url(response) is None
    assert isbnlab.restricted_fields({"X-Plan-Restricted-Fields": "nextEdition"}) == ["nextEdition"]
    assert isbnlab.restricted_fields(None) == []


def test_cover_sizes(respond):
    client, _ = respond("book-cover.json")
    cover = BooksApi(client).get_book_cover_by_isbn("9780765302304")

    assert all(isinstance(s, isbnlab.CoverSize) for s in cover.sizes)
    assert [s.url for s in cover.sizes] == cover.covers
    assert cover.sizes[0].w200 == "https://covers.isbnlab.com/w200/9780765302304.jpg"
    assert cover.sizes[1].w800 == "https://covers.isbnlab.com/w800/9780765302304-01.jpg"

    client, _ = respond("book-cover-elsewhere.json")
    elsewhere = BooksApi(client).get_book_cover_by_isbn("9780765302304")

    assert elsewhere.sizes[1].url == "https://example.com/elsewhere.jpg"
    assert (elsewhere.sizes[1].w200, elsewhere.sizes[1].w400, elsewhere.sizes[1].w800) == (None, None, None)
