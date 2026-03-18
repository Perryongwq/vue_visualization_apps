import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/overview' },
    {
      path: '/overview',
      component: () => import('../views/OverviewView.vue'),
    },
    {
      path: '/checklist',
      component: () => import('../views/ChecklistView.vue'),
    },
    {
      path: '/machine_records',
      component: () => import('../views/MachineRecordsView.vue'),
    },
    {
      path: '/email_records',
      component: () => import('../views/EmailRecordsView.vue'),
    },
    {
      path: '/logout',
      component: () => import('../views/LogoutView.vue'),
    },
    {
      path: '/error',
      component: () => import('../views/ErrorView.vue'),
    },
  ],
})

export default router
