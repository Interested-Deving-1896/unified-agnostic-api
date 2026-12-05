import unittest

from lib.git_repo_inventory import (
    ProviderPage,
    collect_provider_pages,
    combine_provider_results,
)


class ProviderInventoryTests(unittest.TestCase):
    def test_follows_opaque_cursor_until_terminal_page(self):
        calls = []
        def fetch(cursor):
            calls.append(cursor)
            if cursor is None:
                return ProviderPage(({"id": "1"},), "opaque-2", ("page:1",))
            return ProviderPage(({"id": "2"},), None, ("page:2",))
        result = collect_provider_pages(provider="fixture", fetch_page=fetch)
        self.assertEqual(calls, [None, "opaque-2"])
        self.assertTrue(result.complete)
        self.assertEqual(result.pages_read, 2)
        self.assertEqual([x["id"] for x in result.items], ["1", "2"])

    def test_provider_error_preserves_partial_but_incomplete(self):
        def fetch(cursor):
            if cursor is None:
                return ProviderPage(({"id": "1"},), "next")
            raise RuntimeError("fixture failure")
        result = collect_provider_pages(provider="fixture", fetch_page=fetch)
        self.assertFalse(result.complete)
        self.assertEqual(len(result.items), 1)
        self.assertEqual(result.errors, ("provider_page_failed:RuntimeError",))

    def test_repeated_cursor_fails_closed(self):
        result = collect_provider_pages(
            provider="fixture",
            fetch_page=lambda cursor: ProviderPage((), "same"),
        )
        self.assertFalse(result.complete)
        self.assertIn("pagination_cursor_repeated", result.errors)

    def test_page_limit_fails_closed(self):
        result = collect_provider_pages(
            provider="fixture",
            max_pages=2,
            fetch_page=lambda cursor: ProviderPage((), f"cursor-{cursor or 'first'}"),
        )
        self.assertFalse(result.complete)
        self.assertIn("pagination_page_limit_reached", result.errors)
        self.assertEqual(result.pages_read, 2)

    def test_no_provider_results_means_unknown(self):
        self.assertEqual(combine_provider_results([])["inventory_state"], "unknown")

    def test_partial_provider_means_incomplete(self):
        partial = collect_provider_pages(
            provider="fixture",
            fetch_page=lambda cursor: (_ for _ in ()).throw(RuntimeError()),
        )
        combined = combine_provider_results([partial])
        self.assertEqual(combined["inventory_state"], "incomplete")


if __name__ == "__main__":
    unittest.main()
