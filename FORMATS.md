# Instagram data download: follower file formats

This page documents the follower and following files that `followerdiff` reads. All examples use synthetic usernames.

Inside the ZIP, the files sit at `connections/followers_and_following/`.

## followers_1.json (and followers_2.json, followers_3.json, …)

This is a **top-level array**. Each entry holds one follower:

```json
[
  {
    "title": "",
    "media_list_data": [],
    "string_list_data": [
      { "href": "https://www.instagram.com/sample.ana", "value": "sample.ana", "timestamp": 1714000000 }
    ]
  }
]
```

| Field | Meaning |
|---|---|
| `string_list_data[0].value` | the username |
| `string_list_data[0].href` | the profile URL |
| `string_list_data[0].timestamp` | when they followed you, in Unix seconds (UTC) |

Larger accounts get **several files**. Read every `followers_N.json`, not just the first one. The same username can appear in two files; `followerdiff` removes the duplicate.

## following.json

This is an **object** with a `relationships_following` array.

**Exports from 2025 on**: the username is in `title`, `value` is absent, and `href` uses the `/_u/` form:

```json
{
  "relationships_following": [
    {
      "title": "sample.ana",
      "string_list_data": [
        { "href": "https://www.instagram.com/_u/sample.ana", "timestamp": 1713000000 }
      ]
    }
  ]
}
```

**Older exports**: the same shape as the followers file, with the username in `string_list_data[0].value` and an empty `title`.

`followerdiff` takes, in this order: `string_list_data[0].value`, then `title`, then the username in `string_list_data[0].href`.

## HTML versions

If you chose HTML instead of JSON, you get `followers_1.html` and `following.html`. Every profile is a link to `https://www.instagram.com/<username>` (or to `/_u/<username>` in `following.html`), and `followerdiff` reads those links.

## Timestamps

`timestamp` is seconds since 1970-01-01 UTC.

- In Excel: `=A2/86400+DATE(1970,1,1)`, formatted as a date and time.
- In Python: `datetime.fromtimestamp(ts, tz=timezone.utc)`.

## Other files with the same shape

`pending_follow_requests.json`, `recently_unfollowed_profiles.json`, `close_friends.json` and similar files use the same entry shape inside a different wrapper key. `followerdiff list` and `compare` read them too, because the parser looks for `string_list_data` entries at any depth.

## A more detailed reference

[profilemira.com/guides/instagram-followers-json-format](https://profilemira.com/guides/instagram-followers-json-format)
