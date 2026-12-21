from locust import HttpUser, between, task


class ShopUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(5)
    def cpu_heavy(self):
        self.client.get("/cpu")

    @task(1)
    def list_products(self):
        self.client.get("/products")
