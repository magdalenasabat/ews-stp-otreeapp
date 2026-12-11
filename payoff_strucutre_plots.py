#%%
import matplotlib.pyplot as plt
import numpy as np
import matplotlib 




#%%

N = 20 # number of participants
R = 24 # max number of rounds
MaxR = 240 # maximum generated revenue

#%%
# Current payoff structure assumes 
# # MaxR = 240 and it decreases every round by 5
# this makes it that the maximum individual payoff actually increases with time

def current_payoff_structure(N, R, MaxR):
    return [((MaxR - (5* (r))) / (r + N))*(r+1) for r in range(R)]

#%%
# to assure we have a decreasing payoff structure
# we need to assure that the maximum individual payoff decreases with time

def new_payoff_structure(N, R, MaxR):

           
    return [((MaxR //  (r+1) )/ (r+N))*(r+1) for r in range(R)]


#%%
plt.figure(figsize=(10, 6))
plt.plot(current_payoff_structure(N, R, MaxR), label=f'Current payoff structure ( (MaxR - (5* (r-1))) / (r -1 + N) )*r')
plt.plot(new_payoff_structure(N, R, MaxR), label=f'New payoff structure ')
plt.legend()
plt.title(f'Maximum Theoretical Payoff  for N={N} participants and MaxR={MaxR}')
plt.show()


#%%
# Plot both payoff structures as many lines - one line per participant count (1..N) -
# colored using a colormap gradient (Blues = current structure, Reds = new structure).
# Darker shade = higher number of participants.

fig, axes = plt.subplots(1, 2, figsize=(16, 6), sharey=True)

norm = plt.Normalize(vmin=1, vmax=N)
cmap_current = plt.cm.Blues
cmap_new = plt.cm.Reds
cmap_new2 = plt.cm.Greens

for n in range(1, N + 1):
    axes[0].plot(current_payoff_structure(n, R, MaxR), color=cmap_current(norm(n)), linewidth=1)
    axes[1].plot(new_payoff_structure(n, R, MaxR), color=cmap_new(norm(n)), linewidth=1)
 
axes[0].set_title('Current payoff structure')
axes[0].set_xlabel('Round (r)')
axes[0].set_ylabel('Maximal theoretical payoff')

axes[1].set_title('New payoff structure')
axes[1].set_xlabel('Round (r)')



sm_current = plt.cm.ScalarMappable(cmap=cmap_current, norm=norm)
sm_current.set_array([])
fig.colorbar(sm_current, ax=axes[0], label='Number of participants (N)')

sm_new = plt.cm.ScalarMappable(cmap=cmap_new, norm=norm)
sm_new.set_array([])
fig.colorbar(sm_new, ax=axes[1], label='Number of participants (N)')

fig.suptitle(f'Payoff per round across participants 1-{N}, MaxR={MaxR}')
plt.tight_layout()
plt.show()
# plt.savefig(

#%% not plot maximum payoff depending on number of shares

# min_shares = N+r
# max shares= (N-1)*r + N = r*N - r + N = N(r+1) -r
# min_shares : 1 : shares


def current_payoff_range(N, R, MaxR):
    # the equations look a little odd because range starts at 0 and ends at x-1, 
    # maybe fix for the future so that it is more intuitive

    payoff_ranges =np.zeros([R,R,(N-1)*(R-1)+N+1])

    for r in range(R):
        # print(r)

        min_shares = N+r
        max_shares = (N-1)*(r) + N

        # print(min_shares)
        # print(max_shares)
        # for different number of possible inidivdual shares accumulated
        for y in range(r+1):
            # print(y)
            # for different number of possible generated shares
            for x in range(min_shares, max_shares + 1):
                # print(x)
                payoff_ranges[r, y, x ] = ((MaxR - (5* (r))) / x ) * y+1
            
    return payoff_ranges

  

def new_payoff_range(N, R, MaxR):
    return [((MaxR //  (r+1) )/ (r+N))*(r+1) for r in range(R)]



#%%

X=current_payoff_range(N, R, MaxR)

fig, axes = plt.subplots(R,1, figsize=(8,40), sharex=True)

norm = plt.Normalize(vmin=1, vmax=N)
cmap_current = plt.cm.Blues
cmap_new = plt.cm.Reds
cmap_new2 = plt.cm.Greens

for n in range(R):
    axes[n].imshow(X[n,:,:], vmin=0, vmax=80)
    axes[n].set_xticklabels([])
plt.xlim([24,300])
# axes[0].set_title('Current payoff structure')
# axes[0].set_xlabel('Round (r)')
# axes[0].set_ylabel('Maximal theoretical payoff')

# axes[1].set_title('New payoff structure')
# axes[1].set_xlabel('Round (r)')