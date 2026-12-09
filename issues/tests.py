from django.test import TestCase
from django.urls import reverse


class PublicPageTests(TestCase):
    def test_home_page_uses_shared_layout(self):
        response = self.client.get(reverse('issues:home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'issues/home.html')
        self.assertContains(response, 'Issues In. Solutions Out.')

    def test_about_page_uses_shared_layout(self):
        response = self.client.get(reverse('issues:about'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'issues/about.html')
        self.assertContains(response, 'semester MVP')

    def test_unknown_page_is_not_found(self):
        self.assertEqual(self.client.get('/not-a-page/').status_code, 404)
