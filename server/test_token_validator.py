#!/usr/bin/env python3
"""
Script de teste para token_validator.py

Testa a geração e validação de tokens sem precisar do FreeRADIUS.
"""

import sys
import os

# Tenta importar token_validator, mas trata erro de dependência faltando
try:
    from token_validator import generate_token, validate_token
except ImportError as e:
    if 'mysql' in str(e).lower():
        print("=" * 60)
        print("ERRO: Módulo mysql-connector-python não instalado")
        print("=" * 60)
        print("\nPara instalar, execute:")
        print("  pip install mysql-connector-python")
        print("\nOu:")
        print("  python -m pip install mysql-connector-python")
        print("\nVeja o README.md para mais detalhes.")
        sys.exit(1)
    else:
        raise

def test_generation():
    """Testa a geração de token."""
    print("=" * 60)
    print("TESTE: Geração de Token")
    print("=" * 60)
    
    full_name = "Rafael Souza Lima"
    birth_date = "09/03/2001"
    cpf = "11122233344"
    
    # Gera token (função síncrona no Python)
    token = generate_token(full_name, birth_date, cpf)
    
    print(f"Entrada:")
    print(f"  Nome completo: {full_name}")
    print(f"  Data de nascimento: {birth_date}")
    print(f"  CPF: {cpf}")
    print(f"\nToken gerado: {token}")
    print(f"Tamanho: {len(token)} caracteres")
    print()
    
    return token


def test_validation_with_db():
    """Testa validação usando banco de dados."""
    print("=" * 60)
    print("TESTE: Validação com Banco de Dados")
    print("=" * 60)
    
    matricula = input("Digite a matrícula: ").strip()
    token = input("Digite o token: ").strip()
    
    if validate_token(matricula, token):
        print("\n✅ Token VÁLIDO - Access-Accept")
        return True
    else:
        print("\n❌ Token INVÁLIDO - Access-Reject")
        return False


def test_validation_manual():
    """Testa validação manual (sem BD)."""
    print("=" * 60)
    print("TESTE: Validação Manual")
    print("=" * 60)
    
    full_name = input("Nome completo: ").strip()
    birth_date = input("Data de nascimento (DD/MM/AAAA): ").strip()
    cpf = input("CPF (apenas números): ").strip()
    provided_token = input("Token fornecido: ").strip()
    
    generated_token = generate_token(full_name, birth_date, cpf)
    
    print(f"\nToken gerado: {generated_token}")
    print(f"Token fornecido: {provided_token}")
    
    if generated_token.lower() == provided_token.lower():
        print("\n✅ Tokens são IGUAIS - Access-Accept")
        return True
    else:
        print("\n❌ Tokens são DIFERENTES - Access-Reject")
        return False


def test_cipher_simple():
    """Teste rápido de geração de token."""
    print("=" * 60)
    print("TESTE RÁPIDO: Geração de Token")
    print("=" * 60)
    
    full_name = "Rafael Souza Lima"
    birth_date = "09/03/2001"
    cpf = "11122233344"
    
    result = generate_token(full_name, birth_date, cpf)
    
    print(f"Nome: {full_name}")
    print(f"Data: {birth_date}")
    print(f"CPF: {cpf}")
    print(f"\nResultado final: {result}")
    print()


def main():
    """Menu principal de testes."""
    print("\n" + "=" * 60)
    print("TESTE DO VALIDADOR DE TOKENS")
    print("=" * 60)
    print("\nEscolha uma opção:")
    print("1. Testar geração de token")
    print("2. Testar validação manual (sem BD)")
    print("3. Testar validação com banco de dados")
    print("4. Teste rápido (gera token de exemplo)")
    print("0. Sair")
    
    choice = input("\nOpção: ").strip()
    
    if choice == "1":
        test_generation()
    elif choice == "2":
        test_validation_manual()
    elif choice == "3":
        test_validation_with_db()
    elif choice == "4":
        test_cipher_simple()
    elif choice == "0":
        print("Saindo...")
        sys.exit(0)
    else:
        print("Opção inválida!")
        sys.exit(1)
  
if __name__ == "__main__":
    try:
        # Se executado sem argumentos, mostra menu
        if len(sys.argv) == 1:
            main()
        # Se executado com --quick, faz teste rápido
        elif len(sys.argv) == 2 and sys.argv[1] == "--quick":
            test_cipher_simple()
        else:
            main()
    except KeyboardInterrupt:
        print("\n\nInterrompido pelo usuário.")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Erro: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
