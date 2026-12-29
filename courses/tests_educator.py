"""Tests for the educator web pages: access, ownership, create, edit and delete."""
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Profile

from .models import Annotation, Course, Lesson

MEDIA_ROOT = tempfile.mkdtemp()
PASSWORD = "test-pass-12345"


def make_user(username, role):
    user = User.objects.create_user(username, password=PASSWORD)
    Profile.objects.update_or_create(user=user, defaults={"role": role})
    return User.objects.get(pk=user.pk)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class EducatorPageTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.owner = make_user("owner", "educator")
        self.other = make_user("other", "educator")
        self.student = make_user("student", "student")
        self.course = Course.objects.create(title="Motors", description="d", owner=self.owner)
        self.lesson = Lesson.objects.create(
            course=self.course, title="Rotor", description="d", order=1
        )
        self.hotspot = Annotation.objects.create(
            lesson=self.lesson, title="Shaft", order=1,
            position_x=0, position_y=0, position_z=0,
        )
        self.client.force_login(self.owner)

    def object_urls(self):
        """Every page or action that belongs to one educator's own content."""
        course, lesson, hotspot = [self.course.id], [self.lesson.id], [self.hotspot.id]
        get_pages = [
            reverse("educator_course_detail", args=course),
            reverse("educator_course_edit", args=course),
            reverse("educator_lesson_create", args=course),
            reverse("educator_lesson_edit", args=lesson),
            reverse("educator_hotspot_create", args=lesson),
            reverse("educator_hotspot_edit", args=hotspot),
        ]
        delete_actions = [
            reverse("educator_hotspot_delete", args=hotspot),
            reverse("educator_lesson_delete", args=lesson),
            reverse("educator_course_delete", args=course),
        ]
        return get_pages, delete_actions

    def lesson_data(self, **changes):
        data = {
            "title": "Stator", "description": "d", "order": 2, "interaction_guide": "",
            "model_rotation_x": 0, "model_rotation_y": 90, "model_rotation_z": 0,
            "camera_distance_factor": 1, "camera_min_distance_factor": 0.25,
            "camera_max_distance_factor": 6,
        }
        data.update(changes)
        return data

    def hotspot_data(self, **changes):
        data = {
            "title": "Bearing", "description": "", "order": 2,
            "position_x": 1.5, "position_y": -2, "position_z": 0.25,
        }
        data.update(changes)
        return data

    def test_owner_can_open_every_page(self):
        pages, _ = self.object_urls()
        for url in [reverse("educator_dashboard"), reverse("educator_course_create"), *pages]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_another_educator_gets_404_everywhere(self):
        self.client.force_login(self.other)
        pages, deletes = self.object_urls()
        for url in pages:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        for url in deletes:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Annotation.objects.filter(pk=self.hotspot.pk).exists())

    def test_students_and_visitors_cannot_use_the_studio(self):
        for login in (True, False):
            self.client.logout()
            if login:
                self.client.force_login(self.student)
            response = self.client.post(
                reverse("educator_course_create"), {"title": "Nope", "description": "d"}
            )
            self.assertIn(response.status_code, (302, 403))
        self.assertFalse(Course.objects.filter(title="Nope").exists())

    def test_deletes_need_post(self):
        for url in self.object_urls()[1]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)

    def test_create_and_edit_course(self):
        self.client.post(reverse("educator_course_create"), {"title": "Cells", "description": "d"})
        course = Course.objects.get(title="Cells")
        self.assertEqual(course.owner, self.owner)
        response = self.client.post(
            reverse("educator_course_edit", args=[course.id]),
            {"title": "Cell biology", "description": "d"},
        )
        self.assertRedirects(response, reverse("educator_course_detail", args=[course.id]))
        course.refresh_from_db()
        self.assertEqual(course.title, "Cell biology")

    def test_create_lesson_with_model(self):
        model = SimpleUploadedFile("stator.glb", b"glTF" + b"\0" * 60)
        response = self.client.post(
            reverse("educator_lesson_create", args=[self.course.id]),
            self.lesson_data(model_file=model),
        )
        lesson = Lesson.objects.get(title="Stator")
        self.assertRedirects(response, reverse("educator_lesson_edit", args=[lesson.id]))
        self.assertTrue(lesson.model_url.endswith(".glb"))
        self.assertEqual(lesson.model_orientation, {"x": 0, "y": 90, "z": 0})

    def test_new_lesson_suggests_next_order(self):
        response = self.client.get(reverse("educator_lesson_create", args=[self.course.id]))
        self.assertEqual(response.context["form"].initial["order"], 2)

    def test_lesson_edit_validates_zoom_limits(self):
        url = reverse("educator_lesson_edit", args=[self.lesson.id])
        bad = self.client.post(url, self.lesson_data(order=1, camera_min_distance_factor=9))
        self.assertEqual(bad.status_code, 200)
        self.assertIn("camera_min_distance_factor", bad.context["form"].errors)
        good = self.client.post(url, self.lesson_data(order=1, title="Rotor v2"))
        self.assertRedirects(good, reverse("educator_course_detail", args=[self.course.id]))
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Rotor v2")

    def test_create_and_edit_hotspot(self):
        create = reverse("educator_hotspot_create", args=[self.lesson.id])
        again = self.client.post(create, self.hotspot_data(action="save_and_add_another"))
        self.assertRedirects(again, create)
        hotspot = Annotation.objects.get(title="Bearing")
        self.assertEqual(
            (hotspot.position_x, hotspot.position_y, hotspot.position_z), (1.5, -2, 0.25)
        )
        response = self.client.post(
            reverse("educator_hotspot_edit", args=[hotspot.id]),
            self.hotspot_data(title="Ball bearing"),
        )
        self.assertRedirects(response, reverse("educator_lesson_edit", args=[self.lesson.id]))
        hotspot.refresh_from_db()
        self.assertEqual(hotspot.title, "Ball bearing")

    def test_deleting_a_course_removes_its_lessons_and_hotspots(self):
        response = self.client.post(reverse("educator_course_delete", args=[self.course.id]))
        self.assertRedirects(response, reverse("educator_dashboard"))
        self.assertEqual((Lesson.objects.count(), Annotation.objects.count()), (0, 0))

    def test_deleting_a_hotspot_or_lesson_keeps_the_course(self):
        self.client.post(reverse("educator_hotspot_delete", args=[self.hotspot.id]))
        self.assertFalse(Annotation.objects.exists())
        self.client.post(reverse("educator_lesson_delete", args=[self.lesson.id]))
        self.assertFalse(Lesson.objects.exists())
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())
