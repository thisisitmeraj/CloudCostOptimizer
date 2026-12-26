variable "resource_group_name" { type = string }
variable "location" { type = string }
variable "alert_email" {
  type    = string
  default = "admin@example.com"
}
variable "tags" { type = map(string) }
