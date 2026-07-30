from agent import run_agent

if __name__ == "__main__":
    topic = input("Enter a presentation topic: ")
    num_slides = int(input("How many content slides? "))

    run_agent(topic, num_slides)

    print("\nDone! Check output/presentation.pptx")