from langbot.pkg.api.http.docs_proxy import docs_proxy_target, resolve_docs_file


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


def test_resolve_docs_file_finds_the_html_page(tmp_path) -> None:
    page = tmp_path / 'zh' / 'usage' / 'pipelines'
    page.mkdir(parents=True)
    (page / 'readme.html').write_text('pipelines', encoding='utf-8')

    found = resolve_docs_file(str(tmp_path), '/docs/zh/usage/pipelines/readme/')

    assert found == str((page / 'readme.html').resolve())


def test_resolve_docs_file_rejects_parent_segments(tmp_path) -> None:
    assert resolve_docs_file(str(tmp_path), '/docs/../../etc/passwd') is None
