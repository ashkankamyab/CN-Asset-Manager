from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, View

from authentication.mixins import AdminRequiredMixin

from .forms import CloudAccountForm
from .models import CloudAccount


class AccountListView(LoginRequiredMixin, ListView):
    model = CloudAccount
    template_name = 'accounts/list.html'
    context_object_name = 'accounts'


class AccountCreateView(AdminRequiredMixin, CreateView):
    model = CloudAccount
    form_class = CloudAccountForm
    template_name = 'accounts/form.html'
    success_url = reverse_lazy('accounts:list')

    def form_valid(self, form):
        messages.success(self.request, f'Account "{form.instance.account_name}" created.')
        return super().form_valid(form)


class AccountUpdateView(AdminRequiredMixin, UpdateView):
    model = CloudAccount
    form_class = CloudAccountForm
    template_name = 'accounts/form.html'
    success_url = reverse_lazy('accounts:list')

    def form_valid(self, form):
        messages.success(self.request, f'Account "{form.instance.account_name}" updated.')
        return super().form_valid(form)


class AccountTestConnectionView(LoginRequiredMixin, View):
    def post(self, request, pk):
        account = CloudAccount.objects.get(pk=pk)
        try:
            from discovery.discoverer_factory import get_discoverer
            discoverer = get_discoverer(account)
            discoverer.test_connection()
            return JsonResponse({'success': True, 'message': 'Connection successful!'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
