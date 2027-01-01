# How the measurements work

## Time

| Value | Meaning |
| --- | --- |
| Model loading | Importing the library and loading its weights, once per run |
| Preprocessing | Turning pages into images, for models that need them |
| Extraction | The model's own work on all selected pages |
| Processing time | Preprocessing plus extraction. The "fastest" model is chosen by this. |
| Time per page | Processing time divided by pages |

Every run starts a new process, so loading time is always a cold start of the process. The operating system may still have the files in its cache.

Some models load parts of themselves only when the first page arrives. That part then counts as extraction.

## Memory, CPU and GPU

A monitor outside the model process samples the process and all its children about ten times a second.

- **Peak RAM** is the highest memory of the whole process tree, including Python and libraries. Memory that processes share is counted once per process, so models with several processes can look slightly heavier than they are.
- **CPU use** is the average over loading and processing, relative to one core. 200% means two busy cores.
- **GPU use and VRAM** come from NVIDIA's driver. Where the driver cannot report memory per process, the increase over the level before the run is used. They stay empty on machines without an NVIDIA GPU.

## Accuracy

Accuracy exists only when you add a reference file. Otherwise the results say: "Extraction accuracy cannot be verified because reference data is unavailable."

**Text.** Accuracy is 1 minus the character error rate: the edits needed to turn the output into the reference, divided by the length of the reference. Formatting such as Markdown marks and repeated spaces is removed from both first. Word error rate and word match (F1) are also shown. Word match ignores order, so a low accuracy with a high word match points to a different reading order.

**Tables.** Accuracy is the F1 score over table cells. The report also gives the share of found cells that are correct, and the share of expected cells that were found.

The reference must cover exactly the pages you test.

## Reading the results

- One run is one sample. Small differences between models can be noise, so repeat a run before relying on them.
- The leaderboard mixes different users' PDFs. A model used mostly on hard scans looks slower than one used on simple files. Filter by PDF kind and hardware, or compare models within one benchmark.
- Do not compare times between different machines.
- Do not run other heavy work on the worker machine.
