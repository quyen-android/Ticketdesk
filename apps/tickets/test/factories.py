import factory

from apps.accounts.models import User
from apps.tickets.models import Category, Comment, Ticket


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"user_{n}")
    email = factory.LazyAttribute(lambda o: f"{o.username}@ticketdesk.local")
    role = User.Role.CUSTOMER

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        raw_password = extracted or "testpass123"
        self.set_password(raw_password)
        if create:
            self.save()


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category
        django_get_or_create = ["name"]

    name = factory.Sequence(lambda n: f"Danh mục {n}")


class TicketFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Ticket

    title = factory.Faker("sentence", nb_words=6, locale="vi_VN")
    description = factory.Faker("paragraph", locale="vi_VN")
    priority = Ticket.Priority.MEDIUM
    status = Ticket.Status.NEW
    category = factory.SubFactory(CategoryFactory)
    created_by = factory.SubFactory(UserFactory, role=User.Role.CUSTOMER)
    assignee = None


class CommentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Comment

    ticket = factory.SubFactory(TicketFactory)
    author = factory.SubFactory(UserFactory)
    content = factory.Faker("sentence", nb_words=10, locale="vi_VN")
