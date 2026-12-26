import unittest

from research.stair import TocNode, flatten_leaves, validate_toc


class StairSchemaTests(unittest.TestCase):
    def test_flatten_nested_toc_preserves_parent_path(self):
        toc = (
            TocNode("root", "Personal Finance", (
                TocNode("budget", "Budgeting", content_excerpt="Budget excerpt"),
                TocNode("debt", "Debt", content_excerpt="Debt excerpt"),
            )),
        )
        leaves = flatten_leaves(toc)
        self.assertEqual([leaf.node_id for leaf in leaves], ["budget", "debt"])
        self.assertEqual(leaves[0].path, ("Personal Finance", "Budgeting"))
        self.assertEqual(leaves[1].content_excerpt, "Debt excerpt")

    def test_single_leaf_root_is_returned(self):
        leaves = flatten_leaves((TocNode("emi", "Loan EMI", content_excerpt="EMI text"),))
        self.assertEqual(len(leaves), 1)
        self.assertEqual(leaves[0].path, ("Loan EMI",))

    def test_empty_toc_returns_empty_list(self):
        self.assertEqual(flatten_leaves(()), [])

    def test_non_node_root_rejected(self):
        with self.assertRaises(TypeError):
            validate_toc(("not a node",))

    def test_non_node_child_rejected(self):
        with self.assertRaises(TypeError):
            validate_toc((TocNode("root", "Root", ("bad child",)),))

    def test_blank_node_id_or_title_rejected(self):
        for node in (TocNode(" ", "Title"), TocNode("id", "  ")):
            with self.subTest(node=node):
                with self.assertRaises(ValueError):
                    validate_toc((node,))

    def test_non_string_fields_rejected_with_type_error(self):
        with self.assertRaises(TypeError):
            validate_toc((TocNode(1, "Title"),))
        with self.assertRaises(TypeError):
            validate_toc((TocNode("id", "Title", content_excerpt=None),))

    def test_children_must_be_tuple(self):
        with self.assertRaises(TypeError):
            validate_toc((TocNode("root", "Root", children=[]),))

    def test_duplicate_node_ids_rejected(self):
        toc = (TocNode("same", "First"), TocNode("same", "Second"))
        with self.assertRaises(ValueError):
            validate_toc(toc)

    def test_cycles_are_detected(self):
        cyclic = TocNode("root", "Root")
        object.__setattr__(cyclic, "children", (cyclic,))
        with self.assertRaisesRegex(ValueError, "cycle"):
            validate_toc((cyclic,))


if __name__ == "__main__":
    unittest.main()
