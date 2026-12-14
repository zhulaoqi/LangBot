from langbot.pkg.api.http.docs_proxy import docs_proxy_target


def test_docs_proxy_target_keeps_the_readme_path() -> None:
    assert (
        docs_proxy_target(
            'http://langbot-doc:8080',
            '/docs/zh/usage/pipelines/readme/',
            '',
        )
        == 'http://langbot-doc:8080/docs/zh/usage/pipelines/readme/'
    )


def test_docs_proxy_target_adds_the_docs_prefix_and_query() -> None:
    assert (
        docs_proxy_target('http://langbot-doc:8080/', 'zh/usage/pipelines/readme', 'q=1')
        == 'http://langbot-doc:8080/docs/zh/usage/pipelines/readme?q=1'
    )
