# Goal

Create an online game based on an old board game.

## Server side

1. AWS Lambda(s)
    - Python prefered, Typescript second prefrence.
2. Should allow multiple games to be running at the same time.
3. Users need to register
    - Permission to see games to join.
    - Permission to create a game.
4. Minimize AWS charges.
5. Use edge services where appropriate.
6. All orders from clients verified for being allowed.
7. Use Terraform

## Client side

1. Browser based.
    - Should run on mobile browsers as well as desktop

# Context

1. Original rules and other information are in the "Origianl Game Specs" directory.
    - Read for design purposes.
    - Can have original star chart.
    - Would like option of star chart based on actual galaxy/galaxies.

# Request

1. Create directory structure to support development.
    - Tree for Client
    - Tree for Server
    - Tree for project management

---

---

# What is left

## Open question

R22-1. **Changing IP.** You wrote that you can't change the IP after the initial allocation. I read it as "can't change the production plan after submitting", and the production plan now stays changeable (Change button) until the turn ends. Did you mean something else?
   - **Answer:**

## Building now

- Humans and unmet players (R19-3 and the "Humans choose how they appear" decision; see Done.md, decision history).

## Next

- In order: `Prompts/WishList.md`.

---

The full question-and-answer history (rounds 1–26 and every "Decisions Added" note) moved to `Prompts/Done.md`, section "Decision history". New questions go above, under "What is left".

