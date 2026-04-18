from search import search_prompt


def main():
    answer = search_prompt()

    if not answer:
        print("Não foi possível iniciar o chat. Verifique os erros de inicialização.")
        return

    print("Chat iniciado. Digite 'sair' para terminar.\n")

    while True:
        try:
            question = input("PERGUNTA: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not question:
            continue
        if question.lower() in {"sair", "exit", "quit"}:
            break

        try:
            print(f"RESPOSTA: {answer(question)}\n")
        except Exception as err:
            print(f"Erro ao responder: {err}\n")


if __name__ == "__main__":
    main()
