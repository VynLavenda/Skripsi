import unittest

from app.services.absa_engine import analyze_aspects, classify_lexicon


class AspectEngineTests(unittest.TestCase):
    def labels(self, text: str) -> dict[str, str]:
        return {result.aspect: result.label for result in analyze_aspects(text)}

    def test_single_aspect(self) -> None:
        self.assertEqual(self.labels("Produk bagus."), {"produk": "positive"})

    def test_multiple_aspects_and_contrast(self) -> None:
        self.assertEqual(
            self.labels("Produk bagus, tetapi pengiriman lambat dan packing kurang aman."),
            {"produk": "positive", "pengiriman": "negative", "kemasan": "negative"},
        )

    def test_all_five_aspects_keep_distinct_polarities(self) -> None:
        self.assertEqual(
            self.labels(
                "Produknya bagus, harganya terjangkau, pengiriman lambat, "
                "seller sangat responsif, tetapi kemasan bocor."
            ),
            {
                "produk": "positive",
                "harga": "positive",
                "pengiriman": "negative",
                "seller": "positive",
                "kemasan": "negative",
            },
        )

    def test_no_aspect_for_delivery_confirmation_only(self) -> None:
        self.assertEqual(analyze_aspects("Barang sudah diterima."), [])

    def test_price_negation(self) -> None:
        self.assertEqual(self.labels("Harganya tidak mahal."), {"harga": "positive"})

    def test_seller_terms(self) -> None:
        self.assertEqual(
            self.labels("Seller ramah dan responsif."),
            {"seller": "positive"},
        )

    def test_product_and_packaging_are_separate(self) -> None:
        self.assertEqual(
            self.labels("Packing rusak, tetapi barang masih bagus."),
            {"kemasan": "negative", "produk": "positive"},
        )

    def test_shipping_is_separate_from_seller(self) -> None:
        self.assertEqual(
            self.labels("Pengiriman cepat, seller kurang responsif."),
            {"pengiriman": "positive", "seller": "negative"},
        )

    def test_delivery_terms_do_not_alone_create_aspect(self) -> None:
        self.assertEqual(analyze_aspects("Barang sudah sampai."), [])

    def test_service_without_seller_context_is_not_seller(self) -> None:
        self.assertEqual(analyze_aspects("Pelayanan bagus."), [])

    def test_product_negation(self) -> None:
        self.assertEqual(self.labels("Produknya tidak bagus."), {"produk": "negative"})

    def test_empty_and_non_string_input(self) -> None:
        with self.assertRaises(ValueError):
            analyze_aspects("  ")
        with self.assertRaises(TypeError):
            analyze_aspects(None)  # type: ignore[arg-type]

    def test_general_lexicon_baseline(self) -> None:
        self.assertEqual(classify_lexicon("Barang bagus."), "positive")


if __name__ == "__main__":
    unittest.main()
