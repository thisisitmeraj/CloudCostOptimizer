variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
  default     = "rg-costoptimizer-prod"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus"
}

variable "vnet_address_space" {
  type    = list(string)
  default = ["10.0.0.0/16"]
}

variable "aks_subnet_prefix" {
  type    = list(string)
  default = ["10.0.1.0/24"]
}

variable "db_subnet_prefix" {
  type    = list(string)
  default = ["10.0.2.0/24"]
}

variable "private_endpoint_subnet_prefix" {
  type    = list(string)
  default = ["10.0.3.0/24"]
}

variable "redis_name" {
  type = string
}

variable "aks_node_count" {
  type    = number
  default = 3
}

variable "aks_node_vm_size" {
  type    = string
  default = "Standard_D2s_v3"
}

variable "db_admin_password" {
  description = "PostgreSQL admin password"
  type        = string
  sensitive   = true
}

variable "acr_name" {
  type    = string
  default = "acrcostoptimizer"
}

variable "key_vault_name" {
  type    = string
  default = "kv-costoptimizer"
}

variable "tags" {
  type = map(string)
  default = {
    Environment = "production"
    Project     = "cost-optimizer"
    ManagedBy   = "terraform"
  }
}
