# API health

Says whether the API is running.

## Sub-features

- `health`: answers with a status.
- `docs`: the API's own documentation page.

## How to get to it

- `http://localhost:8710/api/health`
- `http://localhost:8710/docs`

## Driving it

- **Health.** Run `curl -s -w ' %{http_code}' localhost:8710/api/health`. Expect `{"status":"ok"} 200`.
- **Unknown address.** Run `curl -s -o /dev/null -w '%{http_code}' localhost:8710/api/nothing`. Expect `404`. Without `-o /dev/null` the reply has a `code` and a `message`, as every error does.
- **Docs.** Run `curl -s -o /dev/null -w '%{http_code}' localhost:8710/docs`. Expect `200`.

## Gotchas

- The website does not call the API yet, so a working page says nothing about the API.
