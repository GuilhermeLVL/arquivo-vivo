# NÃO APLICADO. Este arquivo mostra como a API subiria na AWS. Nenhum recurso foi criado com ele
# e nenhum `terraform plan` rodou contra uma conta.
#
# ECR guarda a imagem, App Runner roda a API com HTTPS e desce para o mínimo quando ninguém usa.
# Os vetores cabem na memória (70 KB), então não há banco aqui. Com milhões de extratos,
# entra um RDS com pgvector e a variável ARQUIVO_PG_URL.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.60" }
  }
}

provider "aws" {
  region = var.regiao
  default_tags { tags = { projeto = "arquivo-vivo" } }
}

variable "regiao" {
  type    = string
  default = "us-east-1" # App Runner não existe em sa-east-1
}

variable "versao" {
  type        = string
  description = "Etiqueta da imagem, de preferência o hash do commit"
}

resource "aws_ecr_repository" "api" {
  name                 = "arquivo-vivo"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_ecr_lifecycle_policy" "poucas" {
  repository = aws_ecr_repository.api.name
  policy = jsonencode({ rules = [{
    rulePriority = 1
    description  = "guarda as 5 últimas imagens"
    selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 5 }
    action       = { type = "expire" }
  }] })
}

data "aws_iam_policy_document" "apprunner" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["build.apprunner.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "ler_ecr" {
  name               = "arquivo-vivo-ler-ecr"
  assume_role_policy = data.aws_iam_policy_document.apprunner.json
}

resource "aws_iam_role_policy_attachment" "ler_ecr" {
  role       = aws_iam_role.ler_ecr.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
}

resource "aws_apprunner_auto_scaling_configuration_version" "pequena" {
  auto_scaling_configuration_name = "arquivo-vivo"
  min_size                        = 1
  max_size                        = 2
  max_concurrency                 = 50
}

resource "aws_apprunner_service" "api" {
  service_name                   = "arquivo-vivo"
  auto_scaling_configuration_arn = aws_apprunner_auto_scaling_configuration_version.pequena.arn

  source_configuration {
    auto_deployments_enabled = false
    authentication_configuration { access_role_arn = aws_iam_role.ler_ecr.arn }
    image_repository {
      image_identifier      = "${aws_ecr_repository.api.repository_url}:${var.versao}"
      image_repository_type = "ECR"
      image_configuration { port = "8080" }
    }
  }

  instance_configuration {
    cpu    = "256"
    memory = "512"
  }

  health_check_configuration {
    protocol = "HTTP"
    path     = "/saude"
  }
}

output "endereco" {
  value = "https://${aws_apprunner_service.api.service_url}"
}
